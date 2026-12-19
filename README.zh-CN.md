[English](README.md) | [简体中文](README.zh-CN.md) | [العربية](README.ar.md)

# FastAPI 文档结构化 OCR 接入、四字段去重与合规审计服务

[![CI](https://github.com/mrhusiling/document-ocr-intake-api/actions/workflows/ci.yml/badge.svg)](https://github.com/mrhusiling/document-ocr-intake-api/actions/workflows/ci.yml)
[![Live Portfolio](https://img.shields.io/badge/在线作品集-mrhusiling.github.io-059669?style=flat-square)](https://mrhusiling.github.io)
[![NDA Privacy](https://img.shields.io/badge/Privacy-NDA_Masked_(**)-0B132B?style=flat-square)](https://github.com/mrhusiling)

> **高性能文档入库后端骨架：集成自适应 1280px 降采样、ISO 7064 Mod 11-2 证件校验码验证、4 字段确定性 SQLite 幂等去重、每日频次限流、Bearer+CIDR 鉴权及 Excel 导出。**

---

## 执行过程演示与成品预览

![Live Execution Demo](assets/demo.gif)

### 处理前后对比（Before 原始输入 → After 成品交付）

![Before and After Preview](assets/preview.png)

> **隐私脱敏说明**：演示图、日志与测试样本中的实体名、邮箱、域名及单号均已按规范使用 `**` 脱敏处理，仓库仅保留通用核心技术实现，不含任何硬编码密钥或真实业务端点。

---

## 适用客户与解决的业务痛点

| 目标客户群体 | 人工痛点 | 自动化收益 |
| :--- | :--- | :--- |
| **知产/法务与档案管理团队** | 业务人员重复上传同一批官方回执导致数据库产生大量脏重复 | 4 字段复合唯一键（文号|文种|日期|类别）实现幂等 Upsert 去重 |
| **合规审核与 KYC 接入团队** | OCR 把 18 位证件号识别错 1 位却未察觉，直接入库引发后续对账失败 | 内置 ISO 7064 Mod 11-2 严格校验码验证，并对敏感字段自动 `**` 脱敏 |
| **接口后端维护团队** | 超高清原图拖垮 CPU OCR 服务，且缺少单条记录每日重传频次保护 | 自动限高宽 1280px 提速，配合单条每日 `daily_limit` 限流与 `hmac` 鉴权 |

---

## 核心功能与处理流程

```mermaid
flowchart LR
    A["Client Payload / Base64 Image"] --> B["Bearer HMAC + CIDR IP Guard"]
    B --> C["1280px Downscale + Mod 11-2 Checksum"]
    C --> D["4-Field Composite Dedup Key"]
    D --> E["SQLite Idempotent Upsert + Daily Limit"]
    E --> F["FastAPI JSON + Styled .xlsx Ledger"]
```

- **标准 FastAPI 路由与单测**：自带 `/health` 与 `/parse` 接口及完整 `TestClient` 自动化测试。
- **4 字段确定性去重键**：保证同一文书多次推送幂等更新而不重复建档。
- **ISO 7064 Mod 11-2 校验器**：自动识别并拦截位数或校验位错误的证件号。
- **安全鉴权与 Excel 台账**：恒定时间 `hmac` Bearer 校验 + CIDR 白名单 + `.xlsx` 台账导出。

---

## 核心代码片段

```python
def make_dedup_key(rec: dict[str, Any]) -> str:
    doc_no = str(rec.get("reg_no") or rec.get("doc_no") or "").strip()
    doc_type = str(rec.get("doc_type") or "").strip()
    issue_date = str(rec.get("issue_date") or "").strip()
    category = str(rec.get("category") or "").strip()
    return f"{doc_no}|{doc_type}|{issue_date}|{category}"
```

---

## 快速运行与自动化测试

```bash
pip install -r requirements.txt
python ocr_intake.py --output-dir out
# 运行单元测试：
python -m unittest discover -s tests -v
```

---

## 需要定制自动化脚本？

欢迎通过 [mrhusiling.github.io](https://mrhusiling.github.io#estimator) 或发送邮件至 `mr.husiling@gmail.com` 提交 1–2 份样例（可脱敏），下单前先为您提供 **20 行免费预览结果**。
