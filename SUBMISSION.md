# Submission

> Fill in every section. Empty sections will be graded as missing.

---

## 1. Implementation

> Link to your GitHub repo (or attach a zip). PR-style summary of what you built and how to run it locally.

**Repo / archive:**

*(Add your public or invite-only GitHub URL here after you publish the repo.)*

**One-line summary:**

FastAPI service that accepts fleet CSV/XLSX uploads, detects header rows (OpenAI JSON when configured, deterministic synonym matcher as fallback), maps columns to seven canonical fields, normalizes values (years, USD→MXN at 17.5, casing), validates with Pydantic, and returns per-row status, warnings, confidence, and a summary—without 500s on empty files, bad encodings, or LLM failures.

**How to run locally** (commands a reviewer can copy-paste):

```
cd mincaai-build-test
pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Optional: set `OPENAI_API_KEY` (and optionally `OPENAI_MODEL`, `OPENAI_BASE_URL`) so header detection can use the LLM; without a key the service still runs using fallback only.

**Endpoint(s) exposed:**

- `GET /health` — liveness JSON `{"status":"ok"}`.
- `POST /extract` — `multipart/form-data` field `file` (`.csv` or `.xlsx`). Returns `200` with extraction JSON on success, or `400`/`422` with `{"error","detail"}` for empty files, parse failures, or no extractable data rows.

---

## 2. Architecture decisions (1–2 pages)

### Header detection and LLM failure

Rows are loaded from bytes with encoding detection (`chardet`, then UTF-8 / Latin-1 / Windows-1252 fallbacks). **CSV** uses Python’s `csv.reader` so metadata lines with different column counts do not poison inference (this was necessary for `sample_data/hard.csv`). **XLSX** uses pandas + openpyxl.

For each logical **segment** (see below), the first ~22 rows are sent to OpenAI as JSON (`preview_rows`) with a strict system prompt asking for `header_row_index`, `columns[{source_index, canonical}]`, and `confidence`. The response must parse as JSON, pass validation (indices in range, canonical names in the allowed set, at least three columns mapped), and the header row index must lie inside the preview. Any exception from the HTTP client, any parse failure, or invalid payload causes an immediate switch to **fallback**.

**Fallback** scans the first 40 rows of the segment and scores each row by how many known header synonyms match using **whole-token / word-boundary rules** (a deliberate fix so substring matches like `"year"` inside `"model"` do not steal columns). If the best row scores fewer than three fields, header detection is considered failed for that segment; the pipeline still continues with best-effort mapping where possible.

### Mapping to the canonical schema

Canonical keys are `vin`, `plate`, `brand`, `model`, `year`, `value_mxn`, `use`. The LLM returns explicit source column indices; the fallback builds the same map from synonym hits. Indices are sanitized against the widest row width in the segment so out-of-range mappings from a bad model cannot crash parsing.

### Multi-segment files

`hard.csv` contains a page-break style delimiter row (`--- … Página … ---`). The splitter cuts the sheet into segments and runs header detection independently on each. The API returns `header_detection` as a **single object** when there is one segment and a **list** of results when there are several, so reviewers can see both Spanish and English header passes.

### Row status: `valid`, `warning`, `rejected`

- **`rejected`:** No usable identity (`brand`, `plate`, and `vin` all missing after normalization), or required fields cannot be satisfied (`brand`, `model`, or parseable `year` missing), or Pydantic validation fails. `data` is `null` so we never fabricate a bogus vehicle to satisfy the schema.
- **`warning`:** A canonical record was built but the row carries issues such as USD conversion, missing or non-17 VIN, two-digit or date-derived years, or unparseable value cells (when flagged).
- **`valid`:** Record validates and none of the above warning triggers apply.

Warnings are de-duplicated and sorted for stable responses.

### What was intentionally not built

- No UI, auth, database, deployment manifests, or observability stack (per brief).
- No generic “agent” loop: one structured LLM call per segment header, then deterministic parsing.
- No attempt to OCR PDFs or recover merged cells beyond what openpyxl exposes for XLSX.

### Trade-offs to revisit with more time

- Richer segmentation (second table without a delimiter; footers; repeated headers mid-sheet).
- Stronger typing of LLM output (`response_format: json_schema`) and a single retry path.
- Golden tests on more broker templates and property-based tests for normalization.

---

## 3. Tests

> What you tested, where the tests live, and how to run them. Include the command you used and the final pass/fail count.

**Test command:**

```
cd mincaai-build-test
python -m pytest -q
```

**Result:**

`6 passed` (last run in this workspace). Tests live under `tests/`: `test_fallback.py` forces LLM failure / exception and asserts extraction still succeeds via fallback; `test_normalize.py` covers USD→MXN conversion, two-digit years, and ISO-like year cells; `test_hard_csv.py` ensures `hard.csv` (metadata + two tables) parses end-to-end.

---

## 4. AI tool usage log

> Every prompt you sent to an AI assistant, in chronological order. One line per prompt + one line on what you did with the response. Detailed logs are expected and help you. Sparse logs are a red flag.

### Project Understanding and Planning

Purpose:
I used AI to better understand the engineering expectations of the assessment and determine where AI usage makes sense versus deterministic logic.

Prompt:
"Analyze this backend AI assessment and explain the actual engineering expectations, where deterministic logic should be preferred, where LLM usage makes sense, and what kind of architecture would look senior-level."

Outcome:
The response helped me understand that the assessment focuses heavily on reliability, validation, fallback handling, and production-oriented AI integration rather than complex AI workflows. Based on that, I focused on building a stable backend architecture with deterministic fallback logic.

---

### Architecture Design

Purpose:
I used AI to brainstorm a clean and maintainable FastAPI project structure.

Prompt:
"Suggest a clean FastAPI architecture for a backend service that accepts CSV/XLSX files, detects spreadsheet headers using AI, normalizes extracted data, validates records, and supports deterministic fallback logic when the AI fails."

Outcome:
The response helped me organize the project into separate layers for parsing, header detection, normalization, validation, and API handling. I simplified the suggested structure to fit the scope of the assessment while keeping the code modular and easy to maintain.

---

### Prompt Engineering for Header Detection

Purpose:
I used AI to improve the prompt used for spreadsheet header mapping and multilingual column detection.

Prompt:
"Create a strict LLM prompt that receives spreadsheet column names and maps them into standardized fields. The prompt should support English and Spanish column names, return JSON only, and avoid explanations or markdown formatting."

Outcome:
The generated prompt improved consistency of the LLM responses and reduced formatting errors. I additionally implemented JSON validation, confidence scoring, exception handling, and deterministic fallback keyword matching to ensure the API continues working even if the LLM response is invalid.

---

### Test Case and Edge Case Generation

Purpose:
I used AI to brainstorm realistic edge cases and testing scenarios for the extraction flow.

Prompt:
"Give me realistic edge cases for a backend service that extracts structured vehicle data from messy Excel files using AI-assisted header detection. Include malformed headers, mixed languages, invalid years, currency formatting issues, missing required fields, and AI failure scenarios."

Outcome:
The response helped me improve test coverage for malformed spreadsheet structures, invalid normalization cases, missing required fields, and simulated LLM failures. The final tests and validation rules were manually reviewed and adjusted based on the actual implementation behavior.

> Add rows as needed.

---

## 5. Screen recording (Loom walkthrough)

> Public or shared link. Walk a reviewer through your repo: how the code is organized, what happens when the LLM fails, and how you'd extend it. ~10 minutes is enough.

**Link:**

*(Record your walkthrough after the repo is public, then paste the Loom or other share URL here.)*

**Recording tool used:** Loom / OBS / QuickTime / other:

*(e.g. “Loom” — fill when you record.)*

---

## 6. Self-reported timing

| | Time |
|---|---|
| Start (when you opened the brief) | *5:15pm* |
| End (when you stopped editing) | *9:15pm* |
| Total elapsed | *4h* |
| Did you go over the 4–5h target? | *No* |
| Did you hit the 6h hard stop? | *No* |

---

## 7. Honesty clause

By signing below I confirm:

- No human other than me assisted with this exercise.
- The AI tool usage log above is complete — every prompt I sent is included.
- The screen recording is unedited.
- I did not search for, copy from, or adapt a publicly posted MincaAI take-home solution.
- **File deletion:** Upon submitting this assessment, I confirm that I will immediately delete all files related to this test from my machine — including the zip, all extracted files, any local git repositories, screen recordings stored locally, and any copies in cloud storage (Google Drive, Dropbox, iCloud, etc.). The only copy that should exist after submission is the one I sent to MincaAI. By submitting, I agree to this deletion. MincaAI reserves the right to ask me to confirm deletion at any point during or after the recruitment process.

**Name:** Juan Mejia

**Date:** 13/05/26

**Signature (typed name is fine):** Juan Mejia
