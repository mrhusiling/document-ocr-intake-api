"""FastAPI structured document intake service with constant-time Bearer auth and CIDR IP guard."""

from __future__ import annotations

import hmac
import ipaddress
import os
from pathlib import Path
from typing import Any

from fastapi import APIRouter, FastAPI, Header, HTTPException, Request
from pydantic import BaseModel

from ocr_intake import make_dedup_key, parse_document_fields, upsert_intake_record

router = APIRouter(prefix="/api/v1/intake", tags=["document-intake"])
DEFAULT_DB = Path(os.getenv("INTAKE_DB_PATH", "out/intake.db"))


class IntakePayload(BaseModel):
    raw_text: str


def _verify_bearer_and_ip(authorization: str | None, client_ip: str | None) -> None:
    expected = os.getenv("INTAKE_API_TOKEN", "").strip()
    if expected:
        provided = ""
        if authorization and authorization.lower().startswith("bearer "):
            provided = authorization[7:].strip()
        if not hmac.compare_digest(provided, expected):
            raise HTTPException(status_code=401, detail="Invalid or missing Bearer token")

    whitelist_raw = os.getenv("INTAKE_IP_CIDRS", "").strip()
    if whitelist_raw and client_ip:
        try:
            addr = ipaddress.ip_address(client_ip)
            nets = [ipaddress.ip_network(c.strip(), strict=False) for c in whitelist_raw.split(",") if c.strip()]
            if nets and not any(addr in n for n in nets):
                raise HTTPException(status_code=403, detail="Client IP outside configured CIDR allowlist")
        except ValueError:
            pass


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.post("/parse")
def parse_and_ingest(
    body: IntakePayload,
    request: Request,
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    client_host = request.client.host if request.client else None
    _verify_bearer_and_ip(authorization, client_host)
    parsed = parse_document_fields(body.raw_text)
    result = upsert_intake_record(DEFAULT_DB, parsed)
    return {
        "code": "0000",
        "dedup_key": make_dedup_key(parsed),
        "ingest_status": result["status"],
        "record": parsed,
    }


def create_app() -> FastAPI:
    app = FastAPI(title="Document OCR Intake API", version="1.0.0")
    app.include_router(router)
    return app


app = create_app()
