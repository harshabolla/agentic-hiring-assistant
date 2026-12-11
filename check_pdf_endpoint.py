import json
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

from api.main import app


job = {
    "title": "Data Scientist",
    "required_skills": ["Python", "pandas", "Data Engineering", "Data Science"],
    "location": "New York City",
}
data_dir = Path(__file__).resolve().parent / "data"
expected_names = {
    "cv_ada.pdf": "Ada",
    "cv_alan.pdf": "Alan",
    "resume_hedy.pdf": "Hedy",
}

with patch.dict("os.environ", {"GOOGLE_API_KEY": "offline-test"}):
    with patch("langchain_google_genai.ChatGoogleGenerativeAI") as mock_chat:
        from agent.graph import candidate_store

        model = mock_chat.return_value.bind_tools.return_value
        model.invoke.return_value = AIMessage(content=json.dumps({
            "recommendation": "verify_missing_information",
            "reasoning": "Scripted response for PDF integration testing.",
            "match_score": None,
        }))

        with TestClient(app) as client:
            for filename, name in expected_names.items():
                before = len(candidate_store)
                response = client.post(
                    "/evaluate/pdf",
                    data={"job": json.dumps(job)},
                    files={"file": (filename, (data_dir / filename).read_bytes(), "application/pdf")},
                )

                assert response.status_code == 200, response.text
                stored = candidate_store[response.headers["X-Evaluation-ID"]]
                assert stored["name"] == name
                assert len(stored) == 7
                assert len(candidate_store) == before + 1
                print(f"PASS: {filename} saved through the PDF endpoint.")