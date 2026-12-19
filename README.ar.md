[English](README.md) | [简体中文](README.zh-CN.md) | [العربية](README.ar.md)

<div dir="rtl">

# واجهة برمجة تطبيقات FastAPI لاستقبال المستندات والفرز ومنع التكرار

</div>

[![CI](https://github.com/mrhusiling/document-ocr-intake-api/actions/workflows/ci.yml/badge.svg)](https://github.com/mrhusiling/document-ocr-intake-api/actions/workflows/ci.yml)
[![Live Portfolio](https://img.shields.io/badge/Interactive_Portfolio-mrhusiling.github.io-059669?style=flat-square)](https://mrhusiling.github.io)
[![NDA Privacy](https://img.shields.io/badge/Privacy-NDA_Masked_(**)-0B132B?style=flat-square)](https://github.com/mrhusiling)

<div dir="rtl">

> **خدمة خلفية متكاملة لاستقبال بيانات OCR: تصغير ذكي للصور إلى 1280 بكسل، التحقق من أرقام الهوية Mod 11-2، منع التكرار بـ 4 حقول في SQLite، حماية Bearer/CIDR، وتصدير Excel.**

---

## عرض التنفيذ الحي ومعاينة النتائج

</div>

![Live Execution Demo](assets/demo.gif)

<div dir="rtl">

### قبل المعالجة ← بعد المعالجة (مخرجات معتمدة)

</div>

![Before and After Preview](assets/preview.png)

<div dir="rtl">

> **ملاحظة الخصوصية (NDA):** تم إخفاء جميع أسماء الشركات والنطاقات والمعرفات التجريبية بالرمز `**`، ولا يحتوي المستودع على أي مفاتيح API أو روابط خاصة.

---

## لمن هذا الحل وما المشكلات التي يعالجها؟

| الفئة المستهدفة | المشكلة اليدوية | النتيجة المؤتمتة |
| :--- | :--- | :--- |
| **فرق التوثيق والملكية الفكرية** | إعادة رفع المستندات يدوياً يسبب تكراراً في قاعدة البيانات | مفتاح مركب من 4 حقول يمنع التكرار بشكل حتمي عبر SQLite |
| **أنظمة التحقق والامتثال KYC** | أخطاء OCR في الأرقام الوطنية المكونة من 18 خانة تمر دون كشف | التحقق الرياضي عبر ISO 7064 Mod 11-2 مع إخفاء البيانات بالرمز `**` |
| **مطوّرو واجهات API** | الصور الكبيرة تستهلك المعالج كما تغيب حدود الطلبات اليومية لكل سجل | تقليص الأبعاد إلى 1280 بكسل مع حماية Bearer وتحديد المعدل اليومي |

---

## المزايا ومخطط سير العمل

</div>

```mermaid
flowchart LR
    A["Client Payload / Base64 Image"] --> B["Bearer HMAC + CIDR IP Guard"]
    B --> C["1280px Downscale + Mod 11-2 Checksum"]
    C --> D["4-Field Composite Dedup Key"]
    D --> E["SQLite Idempotent Upsert + Daily Limit"]
    E --> F["FastAPI JSON + Styled .xlsx Ledger"]
```

<div dir="rtl">

- **خادم FastAPI مختبر بالكامل:** نقاط `/health` و `/parse` مغطاة باختبارات `TestClient`.
- **منع تكرار رباعي الحقول:** دمج رقم المستند ونوعه وتاريخه وفئته لضمان عدم التكرار.
- **فحص ISO 7064 Mod 11-2:** التحقق من خانة التدقيق للأرقام التعريفية قبل الحفظ.
- **حماية Bearer و CIDR:** مقارنة توكن ثابتة الزمن مع تصدير جداول `.xlsx`.

---

## مقتطف من الكود الأساسي

</div>

```python
def make_dedup_key(rec: dict[str, Any]) -> str:
    doc_no = str(rec.get("reg_no") or rec.get("doc_no") or "").strip()
    doc_type = str(rec.get("doc_type") or "").strip()
    issue_date = str(rec.get("issue_date") or "").strip()
    category = str(rec.get("category") or "").strip()
    return f"{doc_no}|{doc_type}|{issue_date}|{category}"
```

<div dir="rtl">

---

## التشغيل السريع والاختبارات الآلية

</div>

```bash
pip install -r requirements.txt
python ocr_intake.py --output-dir out
python -m unittest discover -s tests -v
```

<div dir="rtl">

---

## هل ترغب في معاينة مجانية على بياناتك؟

أرسل 1–2 عينة عبر [mrhusiling.github.io](https://mrhusiling.github.io#estimator) أو البريد `mr.husiling@gmail.com` للحصول على **معاينة مجانية من 20 صفاً** قبل الطلب.

</div>
