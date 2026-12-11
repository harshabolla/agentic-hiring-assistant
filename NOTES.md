# Implementation notes

I used FastAPI for the API, LangGraph for the workflow, and Gemini 3.5 Flash-Lite for live model calls. I added PyMuPDF to read the CVs and used Tesseract as a fallback because one of the three samples was scanned. I added `python-multipart` for the PDF upload route.

I based the extraction rules on the three supplied CVs. Missing fields stay empty. I counted professional experience by calendar month, counted overlapping months once, and excluded internships. I set academic assistantships aside when the CV left their employment status unclear. The salary figures come from the sample table. If the budget is missing, affordability stays unknown.

I tested the JSON endpoint with Gemini and checked that negative experience returns HTTP 422. I used scripted model replies for the three PDF upload tests so I could verify extraction and storage locally. Each upload saved one candidate record.

With more time, I’d test more CV layouts, keep the source line for each extracted field, and replace the in-memory store with a database so records survive a restart.

## Run locally

Install the dependencies from `requirements.txt`. Make sure Tesseract is on `PATH` with English language data available. Copy `.env.example` to `.env` and set `GOOGLE_API_KEY` for live calls.

```powershell
python -m uvicorn api.main:app --reload
```

Open `http://127.0.0.1:8000/docs` to try the endpoints.