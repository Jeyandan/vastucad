# Tamil Nadu Regulations, AI Models & Licensed Integrations

## 1. Verified Regulatory Sources Implemented
- **Tamil Nadu Combined Development and Building Rules, 2019** (`G.O. Ms. No. 18, MAWS, 04.02.2019`): Rules 2, 5, 8, 35, 36, 37, 39, 41, 42, 43, 51, 52, 63, Annexure IV, IX, XIII, XVII, XXII, XXIII.
- **G.O.(Ms).No.194, dated 26.10.2026**: Versioned amendment updating the High-Rise Building threshold from **18.30 m to 19.50 m**, Rule 39 height-graded setbacks, podium rules, Rule 43 accessible washbasin/grab bar specs, Rule 52(6)(d) open kitchen, and Annexure IV EV charging / IT parking norms.
- **G.O.(Ms).No.180, dated 08.10.2026**: Operative Paragraph 5 table for delegation of approval powers to Urban & Rural Local Bodies (CMA Corporations/Municipalities: Residential <= 1,500 sq.m / 16 DU / 14m, Commercial <= 500 sq.m / 14m; Town Panchayats & Village Panchayats: Residential <= 1,200 sq.m / 12 DU / 14m, Commercial <= 500 sq.m / 14m). Approval authority determination is kept strictly separate from building design compliance.

> **Disclaimer:** Automated checks assist pre-submission verification and never replace mandatory certification by Registered Professionals (RA/RE/RSE/RCE/RQA) or sanction by the Competent Authority (CMDA / DTCP / Local Body).

## 2. Optional External Credentials & Licensed Integrations
- `GEMINI_API_KEY`: Required for Gemini structured output interpretation of English/Tamil commands (falls back to deterministic bilingual parser when unset).
- `ODA_CONVERTER_PATH`: Required for native `.dwg` <-> `.dxf` conversion via a licensed ODA File Converter. VastuCAD never renames `.dxf` files to `.dwg`.
- `YOLO_ARCHITECTURAL_MODEL_PATH`: Optional custom YOLO weights for architectural symbol detection; OpenCV Hough line extraction + assisted vector tracing is used by default.
- `PADDLEOCR_LANG`: Optional PaddleOCR installation for scanned drawing text extraction.
