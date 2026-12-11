import json
from pathlib import Path

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, ToolMessage

load_dotenv(dotenv_path=Path(__file__).with_name(".env"))

from agent.graph import graph


evaluation_input = {
    "candidate": {
        "skills": ["Python", "pandas"],
        "years_of_experience": 2.5,
    },
    "job": {
        "title": "Data Scientist",
        "location": "New York City",
        "required_skills": ["Python", "pandas", "Data Engineering", "Data Science"],
        "minimum_experience_years": 2,
    },
}

result = graph.invoke(
    {"messages": [HumanMessage(content=json.dumps(evaluation_input))]},
    config={"recursion_limit": 8},
)

tools_called = {
    message.name
    for message in result["messages"]
    if isinstance(message, ToolMessage)
    and getattr(message, "status", "success") == "success"
}
assert {"score_candidate", "lookup_market_salary"} <= tools_called, tools_called

content = result["messages"][-1].content
if isinstance(content, list):
    content = "".join(
        block["text"]
        for block in content
        if isinstance(block, dict) and block.get("type") == "text"
    )

answer = json.loads(content)
assert set(answer) == {"recommendation", "reasoning", "match_score"}, answer
assert answer["match_score"] == 50.0, answer
assert answer["recommendation"] == "review_documented_gaps", answer
reasoning = answer["reasoning"].casefold()
assert "eur" in reasoning, answer
assert "affordability is unknown" in reasoning, answer

print("PASS: Both tools ran and Gemini returned the expected evaluation.")
print(json.dumps(answer, indent=2))