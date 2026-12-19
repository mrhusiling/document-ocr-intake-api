import base64
import io
import os
import tempfile
import unittest
from pathlib import Path
from PIL import Image
from fastapi.testclient import TestClient

import api_server
from ocr_intake import (
    export_intake_deliverables,
    make_dedup_key,
    mask_sensitive_value,
    optimize_for_ocr,
    parse_document_fields,
    upsert_intake_record,
    verify_mod11_2_id,
)


class TestOCRIntake(unittest.TestCase):
    def test_mod11_2_checksum_validation(self):
        # Construct valid synthetic 18-digit ISO 7064 Mod 11-2 number (not a real person's ID)
        prefix = "11010519900101001"
        weights = [7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2]
        codes = ["1", "0", "X", "9", "8", "7", "6", "5", "4", "3", "2"]
        chk = codes[sum(int(prefix[i]) * weights[i] for i in range(17)) % 11]
        valid_id = prefix + chk
        self.assertTrue(verify_mod11_2_id(valid_id))
        self.assertFalse(verify_mod11_2_id(prefix + ("0" if chk != "0" else "1")))

    def test_image_downsample_and_masking(self):
        img = Image.new("RGB", (2000, 1000), (245, 245, 245))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        b64 = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
        out_bytes = optimize_for_ocr(b64, max_dim=1280)
        out_img = Image.open(io.BytesIO(out_bytes))
        self.assertEqual(max(out_img.size), 1280)
        self.assertEqual(mask_sensitive_value("1234567890", 2, 2), "12**90")

    def test_dedup_upsert_rate_limit_and_api(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            db_path = tmp_dir / "test_intake.db"
            api_server.DEFAULT_DB = db_path
            os.environ["INTAKE_API_TOKEN"] = "demo-secret-token"
            try:
                client = TestClient(api_server.app)
                unauth = client.post("/api/v1/intake/parse", json={"raw_text": "REG: TM-2026-01** | 2026-12-10"})
                self.assertEqual(unauth.status_code, 401)

                r1 = client.post(
                    "/api/v1/intake/parse",
                    headers={"Authorization": "Bearer demo-secret-token"},
                    json={"raw_text": "REG: TM-2026-01** | Type: Notice | 2026-12-10 | Category: Class-09 | Entity: Ac** Co."},
                )
                self.assertEqual(r1.status_code, 200)
                self.assertEqual(r1.json()["ingest_status"], "created")

                parsed = parse_document_fields("REG: TM-2026-01** | Type: Notice | 2026-12-10 | Category: Class-09")
                r2 = upsert_intake_record(db_path, parsed, daily_limit=1)
                self.assertEqual(r2["status"], "rate_limited")

                export_intake_deliverables([parsed], tmp_dir / "out")
                self.assertTrue((tmp_dir / "out" / "intake_ledger.xlsx").exists())
                self.assertEqual(make_dedup_key(parsed), "TM-2026-01**|Notice|2026-12-10|Class-09")
            finally:
                os.environ.pop("INTAKE_API_TOKEN", None)


if __name__ == "__main__":
    unittest.main()
