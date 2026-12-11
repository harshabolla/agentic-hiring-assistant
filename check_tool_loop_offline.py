from unittest.mock import patch

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

from agent.prompts import SYSTEM_PROMPT


with patch("langchain_google_genai.ChatGoogleGenerativeAI") as mock_chat:
    model = mock_chat.return_value.bind_tools.return_value
    model.invoke.side_effect = [
        AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "lookup_market_salary",
                    "args": {
                        "role": "Data Scientist",
                        "location": "New York City",
                    },
                    "id": "call_1",
                }
            ],
        ),
        AIMessage(content="Evaluation complete."),
    ]

    # Import here because graph.py creates the Gemini client at import time.
    from agent.graph import graph

    result = graph.invoke(
        {"messages": [HumanMessage(content="Look up the market salary.")]},
        config={"recursion_limit": 8},
    )

calls = model.invoke.call_args_list
assert len(calls) == 2, f"Expected two model calls, got {len(calls)}."

second_call_messages = calls[1].args[0]
tool_result = second_call_messages[-1]
assert isinstance(tool_result, ToolMessage), "The second call did not receive a tool result."
assert tool_result.tool_call_id == "call_1"
assert "75000" in str(tool_result.content)
assert isinstance(result["messages"][-1], AIMessage)

for turn, call in enumerate(calls, start=1):
    first_message = call.args[0][0]
    assert isinstance(first_message, SystemMessage), f"Model call {turn} is missing the system prompt."
    assert first_message.content == SYSTEM_PROMPT

print("PASS: The salary tool returned its result to the agent.")
print("PASS: Both model calls received the system prompt.")