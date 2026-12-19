[English](README.md) | [简体中文](README.zh-CN.md) | [العربية](README.ar.md)

# FastAPI Structured Document OCR Intake, Dedup & Audit API

[![CI](https://github.com/mrhusiling/document-ocr-intake-api/actions/workflows/ci.yml/badge.svg)](https://github.com/mrhusiling/document-ocr-intake-api/actions/workflows/ci.yml)
[![Live Portfolio](https://img.shields.io/badge/Interactive_Portfolio-mrhusiling.github.io-059669?style=flat-square)](https://mrhusiling.github.io)
[![NDA Privacy](https://img.shields.io/badge/Privacy-NDA_Masked_(**)-0B132B?style=flat-square)](https://github.com/mrhusiling)

> **Production FastAPI document ingestion pattern featuring EXIF-safe 1280px OCR pre-resizing, ISO 7064 Mod 11-2 ID checksum validation, 4-field SQLite deduplication, daily per-item hit throttling, CIDR/Bearer guards, and styled Excel ledgers.**

---

## Live Execution & Deliverable Preview

![Live Execution Demo](assets/demo.gif)

### Before → After Verified Deliverable

![Before and After Preview](assets/preview.png)

> **NDA Privacy Notice:** All sample client names, reference numbers, domains, and emails use `**` masking to protect client confidentiality. No source credentials or private endpoints are included.

---

## Who Needs This & Client Pain Points

| Typical Client | Manual Bottleneck | Automated Outcome |
| :--- | :--- | :--- |
| **Legal & IP Docketing Teams** | Repeated PDF/scan uploads create duplicate registry entries across weekly filings | 4-field key (`reg_no|doc_type|issue_date|category`) deduplicates retries idempotently |
| **Compliance & KYC Backends** | OCR typos in 18-digit registry/ID strings silently slip into master databases | Validates ISO 7064 Mod 11-2 check digits and masks logs with `**` |
| **SaaS API Maintainers** | High-res mobile scans time out CPU OCR workers and lack per-item rate caps | EXIF-transposes and caps longest side to `1280px` while enforcing daily hit quotas |

---

## Features & Pipeline Architecture

```mermaid
flowchart LR
    A["Client Payload / Base64 Image"] --> B["Bearer HMAC + CIDR IP Guard"]
    B --> C["1280px Downscale + Mod 11-2 Checksum"]
    C --> D["4-Field Composite Dedup Key"]
    D --> E["SQLite Idempotent Upsert + Daily Limit"]
    E --> F["FastAPI JSON + Styled .xlsx Ledger"]
```

- **FastAPI Endpoint + Tests:** Includes `/api/v1/intake/health` and `/api/v1/intake/parse` tested via `TestClient`.
- **4-Field Deterministic Dedup:** Combines `reg_no`, `doc_type`, `issue_date`, and `category` to prevent duplicate inserts.
- **ISO 7064 Mod 11-2 Validator:** Verifies 18-digit checksums before committing records.
- **Constant-Time Bearer & CIDR Guard:** Uses `hmac.compare_digest` and optional `INTAKE_IP_CIDRS` network allowlisting.

---

## Core Code Highlights

```python
def make_dedup_key(rec: dict[str, Any]) -> str:
    doc_no = str(rec.get("reg_no") or rec.get("doc_no") or "").strip()
    doc_type = str(rec.get("doc_type") or "").strip()
    issue_date = str(rec.get("issue_date") or "").strip()
    category = str(rec.get("category") or "").strip()
    return f"{doc_no}|{doc_type}|{issue_date}|{category}"
```

---

## Quick Start & Automated Tests

```bash
pip install -r requirements.txt
python ocr_intake.py --output-dir out
# Run unit test suite:
python -m unittest discover -s tests -v
```

---

## Want a Custom Automation Pipeline?

Send 1–2 representative sample files or requirements via [mrhusiling.github.io](https://mrhusiling.github.io#estimator) (or email `mr.husiling@gmail.com`) to get a **free 20-row sample preview** before ordering.
