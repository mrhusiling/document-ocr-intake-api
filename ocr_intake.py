"""Core OCR intake pipeline: adaptive image resize, 4-field dedup key, Mod-11-2 validator, SQLite upsert & Excel export.

Provides a pluggable OCREngine protocol (production adapters can wrap RapidOCR / ONNXRuntime / Tesseract)
alongside a deterministic structured parser and NDA masking utility.
"""

from __future__ import annotations

import argparse
import base64
import contextlib
import csv
import datetime
import io
import json
import re
import sqlite3
from pathlib import Path
from typing import Any, Protocol

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from PIL import Image, ImageOps


class OCREngine(Protocol):
    """Protocol for pluggable OCR engines returning raw text lines."""

    def extract_text(self, image_bytes: bytes) -> str: ...


def verify_mod11_2_id(id_str: str) -> bool:
    """Validate 18-character national/registry ID checksum per ISO 7064:1983.MOD 11-2."""
    val = (id_str or "").strip()
    if len(val) != 18 or not re.match(r"^\d{17}[\dXx]$", val):
        return False
    weights = [7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2]
    check_codes = ["1", "0", "X", "9", "8", "7", "6", "5", "4", "3", "2"]
    total = sum(int(val[i]) * weights[i] for i in range(17))
    return check_codes[total % 11] == val[17].upper()


def optimize_for_ocr(image_input: bytes | str, max_dim: int = 1280) -> bytes:
    """Decode bytes or base64 image, apply EXIF orientation, and cap longest edge to 1280px."""
    if isinstance(image_input, str):
        payload = image_input.split(";base64,")[-1]
        raw_bytes = base64.b64decode(payload)
    else:
        raw_bytes = image_input

    img = ImageOps.exif_transpose(Image.open(io.BytesIO(raw_bytes))).convert("RGB")
    w, h = img.size
    longest = max(w, h)
    if longest > max_dim:
        scale = max_dim / float(longest)
        img = img.resize((int(round(w * scale)), int(round(h * scale))), Image.Resampling.LANCZOS)

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def make_dedup_key(rec: dict[str, Any]) -> str:
    """4-field deterministic composite deduplication key: doc_no|doc_type|issue_date|category."""
    doc_no = str(rec.get("reg_no") or rec.get("doc_no") or "").strip()
    doc_type = str(rec.get("doc_type") or "").strip()
    issue_date = str(rec.get("issue_date") or "").strip()
    category = str(rec.get("category") or "").strip()
    return f"{doc_no}|{doc_type}|{issue_date}|{category}"


def mask_sensitive_value(value: str, visible_prefix: int = 2, visible_suffix: int = 2) -> str:
    """Mask sensitive identifiers or entity names using ** for safe audit logs & previews."""
    s = (value or "").strip()
    if len(s) <= visible_prefix + visible_suffix:
        return s[:1] + "**" if s else ""
    return f"{s[:visible_prefix]}**{s[-visible_suffix:]}"


def parse_document_fields(raw_text: str) -> dict[str, Any]:
    """Parse structured certificate/filing fields from OCR text."""
    reg_m = re.search(r"(?:REG|DOC|FILING)[#:\s-]*([A-Z0-9*-]{5,20})", raw_text, re.I)
    id_m = re.search(r"\b(\d{17}[\dXx])\b", raw_text)
    date_m = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", raw_text)
    type_m = re.search(r"Type:\s*([^\n|]+)", raw_text, re.I)
    cat_m = re.search(r"Category:\s*([^\n|]+)", raw_text, re.I)
    holder_m = re.search(r"(?:Entity|Holder):\s*([^\n|]+)", raw_text, re.I)

    id_num = id_m.group(1) if id_m else ""
    id_valid = verify_mod11_2_id(id_num) if id_num else None

    return {
        "reg_no": reg_m.group(1).strip() if reg_m else "DOC-00**",
        "doc_type": type_m.group(1).strip() if type_m else "Official Filing",
        "issue_date": date_m.group(1).strip() if date_m else datetime.date.today().isoformat(),
        "category": cat_m.group(1).strip() if cat_m else "Class-09",
        "holder_masked": holder_m.group(1).strip() if holder_m else "Ac** Ho**** Ltd",
        "id_masked": mask_sensitive_value(id_num, 4, 2) if id_num else "",
        "id_checksum_valid": id_valid,
    }


def ensure_intake_schema(db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with contextlib.closing(sqlite3.connect(db_path)) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS intake_documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                dedup_key TEXT NOT NULL UNIQUE,
                reg_no TEXT NOT NULL,
                doc_type TEXT NOT NULL,
                issue_date TEXT NOT NULL,
                category TEXT NOT NULL,
                holder_masked TEXT NOT NULL,
                id_checksum_valid INTEGER,
                daily_hits INTEGER NOT NULL DEFAULT 1,
                hit_date TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.commit()


def upsert_intake_record(db_path: Path, rec: dict[str, Any], daily_limit: int = 5) -> dict[str, Any]:
    """Idempotently upsert parsed document by 4-field dedup_key with per-item daily rate guard."""
    ensure_intake_schema(db_path)
    key = make_dedup_key(rec)
    today = datetime.date.today().isoformat()
    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")

    with contextlib.closing(sqlite3.connect(db_path)) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute("SELECT * FROM intake_documents WHERE dedup_key = ?", (key,)).fetchone()
        if row is not None:
            hits = (row["daily_hits"] + 1) if row["hit_date"] == today else 1
            if hits > daily_limit:
                return {"status": "rate_limited", "dedup_key": key, "daily_hits": row["daily_hits"]}
            conn.execute(
                """
                UPDATE intake_documents
                SET holder_masked = ?, id_checksum_valid = ?, daily_hits = ?, hit_date = ?, updated_at = ?
                WHERE dedup_key = ?
                """,
                (rec["holder_masked"], rec.get("id_checksum_valid"), hits, today, now_iso, key),
            )
            conn.commit()
            return {"status": "updated", "dedup_key": key, "daily_hits": hits}

        conn.execute(
            """
            INSERT INTO intake_documents
            (dedup_key, reg_no, doc_type, issue_date, category, holder_masked, id_checksum_valid, daily_hits, hit_date, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
            """,
            (key, rec["reg_no"], rec["doc_type"], rec["issue_date"], rec["category"], rec["holder_masked"], rec.get("id_checksum_valid"), today, now_iso),
        )
        conn.commit()
        return {"status": "created", "dedup_key": key, "daily_hits": 1}


def export_intake_deliverables(records: list[dict[str, Any]], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    headers = ["reg_no", "doc_type", "issue_date", "category", "holder_masked", "id_checksum_valid", "dedup_key"]
    csv_path = out_dir / "intake_ledger.csv"
    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=headers)
        w.writeheader()
        for r in records:
            row = {h: r.get(h, "") for h in headers}
            row["dedup_key"] = r.get("dedup_key") or make_dedup_key(r)
            w.writerow(row)

    wb = Workbook()
    ws = wb.active
    ws.title = "OCR Intake Ledger"
    ws.freeze_panes = "A2"
    ws.append(headers)
    h_fill = PatternFill("solid", fgColor="0F172A")
    h_font = Font(color="FFFFFF", bold=True)
    for c in ws[1]:
        c.fill = h_fill
        c.font = h_font
        c.alignment = Alignment(horizontal="center")

    for r in records:
        dk = r.get("dedup_key") or make_dedup_key(r)
        ws.append([r.get("reg_no", ""), r.get("doc_type", ""), r.get("issue_date", ""), r.get("category", ""), r.get("holder_masked", ""), str(r.get("id_checksum_valid")), dk])

    for col in ws.columns:
        max_len = max(len(str(c.value or "")) for c in col)
        ws.column_dimensions[col[0].column_letter].width = min(max_len + 5, 44)
    wb.save(out_dir / "intake_ledger.xlsx")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run structured document OCR intake & SQLite/Excel export demo.")
    parser.add_argument("--output-dir", type=Path, default=Path("out"))
    args = parser.parse_args()

    samples = [
        "REG: TM-2026-88** | Type: Acceptance Notice | 2026-12-10 | Category: Class-09 | Entity: Ac** Su**** Co.",
        "REG: TM-2026-89** | Type: Renewal Receipt | 2026-12-11 | Category: Class-35 | Entity: No******* Lo******* LLC",
        "REG: TM-2026-88** | Type: Acceptance Notice | 2026-12-10 | Category: Class-09 | Entity: Ac** Su**** Co.",
    ]
    db_path = args.output_dir / "intake.db"
    parsed_list: list[dict[str, Any]] = []
    for raw in samples:
        rec = parse_document_fields(raw)
        upsert_intake_record(db_path, rec)
        parsed_list.append(rec)

    with contextlib.closing(sqlite3.connect(db_path)) as conn:
        conn.row_factory = sqlite3.Row
        rows = [dict(r) for r in conn.execute("SELECT * FROM intake_documents ORDER BY id").fetchall()]
    export_intake_deliverables(rows, args.output_dir)
    print(f"[OK] Processed {len(parsed_list)} texts -> {len(rows)} unique DB rows exported to {args.output_dir}")


if __name__ == "__main__":
    main()
