import os
from pathlib import Path

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, ToolMessage

load_dotenv(dotenv_path=Path(__file__).with_name(".env"))


if not os.getenv("GOOGLE_API_KEY"):
    raise SystemExit("GOOGLE_API_KEY is missing. Check the .env next to this script.")



from agent.graph import graph

result = graph.invoke(
    {
        "messages": [
            HumanMessage(
                content=(
                    "Use lookup_market_salary for Data Scientist in New York City. "
                    "After the tool responds, state the median salary and currency."
                )
            )
        ]
    },
    config={"recursion_limit": 8},
)

messages = result["messages"]
salary_ran = any(
    isinstance(message, ToolMessage)
    and message.name == "lookup_market_salary"
    and getattr(message, "status", "success") == "success"
    for message in messages
)

print("Salary tool succeeded:", salary_ran)
print("Final message type:", type(messages[-1]).__name__)
print("Final answer:", messages[-1].content)