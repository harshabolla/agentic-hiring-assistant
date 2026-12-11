# agentic-hiring-assistant

A FastAPI and LangGraph hiring assistant that reads CVs (with Tesseract OCR fallback for scanned PDFs), extracts structured candidate metadata, compares documented skills against job requirements, and uses Gemini to summarize the evidence for a human reviewer. Includes a single-file recruiter console and requirement-by-requirement walkthrough UI served at `GET /`.

## How an evaluation works

1. **Read the candidate profile.** FastAPI accepts structured JSON (`POST /evaluate`) or a PDF with a job description (`POST /evaluate/pdf` and `POST /evaluate/pdf/stream`). For PDFs, PyMuPDF reads each page. Pages with fewer than 12 native words go through Tesseract OCR, and the reader combines the text in page order.
2. **Extract evidence.** The PDF extractor captures `name`, `surname`, `linkedin_url`, `years_of_experience`, `technologies`, `location`, and `candidate_role`. It counts overlapping employment months once and excludes internships. Its rules were developed against the three sample CVs.
3. **Run the agent.** LangGraph sends `SYSTEM_PROMPT` and conversation history to Gemini (`gemini-3.5-flash-lite`). When Gemini requests a tool (`score_candidate` or `lookup_market_salary`), `ToolNode` runs it and returns the result back to the agent. The API sets `recursion_limit=8` to bound the loop.
4. **Calculate skill coverage.** `score_candidate` trims whitespace, folds case, and deduplicates required skills before comparing them. Matching `Python` and `pandas` against four distinct requirements gives `50.0%`. With no valid requirements, the score is `null`. `lookup_market_salary` supplies EUR salary context from a bundled benchmark table and labels fallback estimates.
5. **Persist and return the assessment.** After the final model turn, the graph stores candidate metadata in memory (`candidate_store`) under an evaluation ID. FastAPI validates the final JSON as `EvaluationResponse` and returns the ID in `X-Evaluation-ID` (or in the `complete` NDJSON event for `/evaluate/pdf/stream`). Stored records last for the lifetime of the server process.

## Run locally on Windows

From the folder containing `requirements.txt`, create a Python 3.11 virtual environment and install dependencies. For scanned PDFs (such as `data/cv_ada.pdf`), install Tesseract with English language data and add it to `PATH`.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
tesseract --list-langs
Copy-Item .env.example .env
```

Set `GOOGLE_API_KEY` in your local `.env` file, then start the API:

```powershell
.\.venv\Scripts\python.exe -m uvicorn api.main:app --reload
```

Open:
- **Live Evaluation Console & Walkthrough UI:** `http://127.0.0.1:8000/`
- **Swagger API Docs:** `http://127.0.0.1:8000/docs`

## API routes

| Endpoint | Input | Result |
|---|---|---|
| `GET /` | None | Recruiter console & interactive walkthrough (`frontend/index.html`) |
| `GET /health` | None | API process status (`{"status": "ok"}`) |
| `POST /evaluate` | JSON (`EvaluationRequest`: `candidate` + `job`) | `EvaluationResponse` + `X-Evaluation-ID` header |
| `POST /evaluate/pdf` | Multipart form (`file` PDF up to 8 MiB + `job` JSON) | `EvaluationResponse` + `X-Evaluation-ID` header |
| `POST /evaluate/pdf/stream` | Multipart form (`file` PDF up to 8 MiB + `job` JSON) | NDJSON progress events (`upload_validated` … `complete` / `error`) |

## Verify the workflow

Run the offline checks from the project root (these use scripted model replies and do not call Gemini):

```powershell
.\.venv\Scripts\python.exe check_score_candidate.py
.\.venv\Scripts\python.exe check_tool_loop_offline.py
```

With Tesseract installed on `PATH`, run the PDF and metadata checks:

```powershell
.\.venv\Scripts\python.exe check_candidate_metadata.py
.\.venv\Scripts\python.exe check_metadata_extraction.py
.\.venv\Scripts\python.exe check_metadata_persistence.py
.\.venv\Scripts\python.exe check_pdf_endpoint.py
```

Live Gemini checks (require `GOOGLE_API_KEY` in `.env`):

```powershell
.\.venv\Scripts\python.exe check_tool_loop.py
.\.venv\Scripts\python.exe check_hiring_prompt.py
```

## Project files

- [api/main.py](api/main.py) — FastAPI routes (`GET /`, `/health`, `/evaluate`, `/evaluate/pdf`, `/evaluate/pdf/stream`), request/response validation, and NDJSON streaming.
- [frontend/index.html](frontend/index.html) — Light-theme recruiter console, live pipeline visualizer, and Part 0–6 guided walkthrough.
- [agent/graph.py](agent/graph.py) — LangGraph workflow, system prompt injection, tool routing, and `save_candidate_metadata` node.
- [agent/tools.py](agent/tools.py) — `lookup_market_salary` and `score_candidate` tools.
- [agent/prompts.py](agent/prompts.py) — Production `SYSTEM_PROMPT`.
- [agent/cv_reader.py](agent/cv_reader.py) & [agent/metadata_extractor.py](agent/metadata_extractor.py) — Per-page PyMuPDF/Tesseract extraction and 7-field `CandidateMetadata` parsing.
- [NOTES.md](NOTES.md) & [ANSWERS.md](ANSWERS.md) — Implementation assumptions and Part 6 architecture answers.
