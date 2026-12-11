from pathlib import Path
from unittest.mock import patch

from langchain_core.messages import AIMessage, HumanMessage

from agent.cv_reader import extract_pdf_text
from agent.metadata_extractor import extract_candidate_metadata


data_dir = Path(__file__).resolve().parent / "data"
pdfs = sorted(data_dir.glob("*.pdf"))
assert len(pdfs) == 3, f"Expected three sample PDFs, found {len(pdfs)}"

with patch("langchain_google_genai.ChatGoogleGenerativeAI") as mock_chat:
    from agent.graph import candidate_store, graph

    model = mock_chat.return_value.bind_tools.return_value

    for pdf in pdfs:
        metadata = extract_candidate_metadata(extract_pdf_text(pdf))
        records_before = len(candidate_store)

        model.invoke.side_effect = [
            AIMessage(
                content="",
                tool_calls=[{
                    "name": "lookup_market_salary",
                    "args": {"role": "Data Scientist", "location": "New York City"},
                    "id": "call_1",
                }],
            ),
            AIMessage(content="Evaluation complete."),
        ]

        result = graph.invoke(
            {
                "messages": [HumanMessage(content="Evaluate the candidate.")],
                "candidate_metadata": metadata,
            },
            config={"recursion_limit": 8},
        )

        evaluation_id = result["evaluation_id"]
        assert candidate_store[evaluation_id] == metadata.model_dump(mode="json")
        assert len(candidate_store) == records_before + 1
        print(f"PASS: {pdf.name} saved once with all seven fields")