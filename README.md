# agentic-hiring-assistant
A FastAPI and LangGraph hiring assistant that reads CVs with OCR, compares documented skills against job requirements, and uses Gemini to summarize the evidence for a human reviewer.
Agentic Hiring Assistant
A recruiter can submit a CV and a job description to see which required skills the CV documents, where evidence is missing, and how the candidate’s experience compares with the role. The API returns a structured summary for a human reviewer. The match score measures coverage of listed skills. The reviewer makes the hiring decision.
How an evaluation works
1. Read the candidate profile. FastAPI accepts structured JSON or a PDF with a job description. For PDFs, PyMuPDF reads each page. Pages with fewer than 12 native words go through Tesseract OCR, and the reader combines the text in page order.
2. Extract evidence. The PDF extractor captures name, surname, LinkedIn URL, years of experience, technologies, location, and candidate role. It counts overlapping employment months once and excludes internships. Its rules were developed against the three sample CVs.
3. Run the agent. LangGraph sends the system prompt and conversation history to Gemini. When Gemini requests a tool, the graph runs it and sends the result back to the agent. The API sets a graph step limit to bound the loop.
4. Calculate skill coverage. The scoring tool trims whitespace, folds case, and deduplicates required skills before comparing them. Matching Python and pandas against four distinct requirements gives 50%. With no valid requirements, the score is null. A separate tool supplies salary context from a bundled EUR benchmark table and labels fallback estimates.
5. Return the assessment. After the final model turn, the graph stores candidate metadata in memory under an evaluation ID. The API validates the final JSON and returns the ID in the X-Evaluation-ID response header. Stored records last for the lifetime of the server process.
Run locally on Windows
From the folder containing requirements.txt, create a Python 3.11 virtual environment and install the dependencies. For scanned PDFs, install Tesseract with English language data and make its executable available on PATH.
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
tesseract --list-langs
Copy-Item .env.example .env
On first setup, set GOOGLE_API_KEY in your local .env file. Start the API from the same folder.
.\.venv\Scripts\python.exe -m uvicorn api.main:app --reload
Open the local API docs to try either input format.
Endpoint	Input	Result
GET /health	None	API process status
POST /evaluate	JSON with candidate and job objects	Structured assessment
POST /evaluate/pdf	Multipart form with a PDF in file and a JSON job description in job	Structured assessment from a CV up to 8 MiB


Try a reproducible example
In the API docs, open POST /evaluate, select Try it out, and submit this body.
{
  "candidate": {
    "name": "Example Candidate",
    "skills": ["Python", "pandas"],
    "experience_years": 2.5,
    "location": "New York City"
  },
  "job": {
    "title": "Data Scientist",
    "required_skills": ["Python", "pandas", "Data Engineering", "Data Science"],
    "minimum_experience_years": 2,
    "location": "New York City"
  }
}
Example response. The model’s wording can vary.
{
  "recommendation": "review_documented_gaps",
  "reasoning": "The profile documents Python and pandas and meets the two-year experience minimum. Evidence for Data Engineering and Data Science is missing. The sample median salary is 75,000 EUR. Affordability is unknown.",
  "match_score": 50
}
Verify the workflow
Run these checks from the project root. The tool-loop and PDF endpoint checks below use scripted model replies, so they can exercise routing and persistence without a paid model call. The PDF check also needs Tesseract for the scanned fixture.
.\.venv\Scripts\python.exe check_score_candidate.py
.\.venv\Scripts\python.exe check_tool_loop_offline.py
.\.venv\Scripts\python.exe check_pdf_endpoint.py
- [API implementation](api/main.py) contains request validation, the two input paths, and response parsing.
- [Graph](agent/graph.py) and [tools](agent/tools.py) implement routing, skill scoring, salary lookup, and metadata persistence.
- [PDF reader](agent/cv_reader.py) and [metadata extractor](agent/metadata_extractor.py) turn documents into structured evidence.
- [Implementation notes](NOTES.md) explain assumptions and limitations. [Design questions](ANSWERS.md) discuss extensions such as durable state and human approval.
