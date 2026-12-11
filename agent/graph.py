from langchain_core.messages import SystemMessage
from langchain_core.runnables import RunnableConfig
from langchain_openai import ChatOpenAI
from langgraph.graph import END, StateGraph
from langgraph.prebuilt import ToolNode
from agent.prompts import SYSTEM_PROMPT
from agent.state import AgentState
from agent.tools import lookup_market_salary, score_candidate
from langchain_google_genai import ChatGoogleGenerativeAI
from uuid import uuid4
# ---------------------------------------------------------------------------
# Model + tool binding
# ---------------------------------------------------------------------------

tools = [lookup_market_salary, score_candidate]
llm = ChatGoogleGenerativeAI(
    model="gemini-3.5-flash-lite"
)
model = llm.bind_tools(tools)

# ---------------------------------------------------------------------------
# Nodes
# ---------------------------------------------------------------------------


def _emit(config: RunnableConfig | None, event: dict) -> None:
    if not config:
        return
    on_event = config.get("configurable", {}).get("on_event")
    if callable(on_event):
        on_event(event)


def agent_node(state: AgentState, config: RunnableConfig | None = None) -> dict:
    """Call Gemini with the system prompt and conversation history."""
    turn = sum(1 for msg in state["messages"] if msg.type == "ai") + 1
    _emit(
        config,
        {
            "type": "progress",
            "stage": "agent_evaluating",
            "status": "active",
            "turn": turn,
            "message": f"Agent evaluating (turn {turn})",
        },
    )
    # The starter passed only conversation history, omitting the system prompt.
    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        *state["messages"],
    ]
    response = model.invoke(messages)
    return {"messages": [response]}


# ---------------------------------------------------------------------------
# Routing
# ---------------------------------------------------------------------------


def should_continue(state: AgentState) -> str:
    """Choose the next node after the agent responds."""
    last_message = state["messages"][-1]

    # The old branch ended the graph before the requested tool could run.
    if last_message.tool_calls:
        return "continue"

    if "candidate_metadata" in state:
        return "save"

    return "end"



candidate_store: dict[str, dict] = {}


def save_candidate_metadata(
    state: AgentState, config: RunnableConfig | None = None
) -> dict:
    """Store a snapshot of the candidate record under an evaluation ID."""
    evaluation_id = uuid4().hex
    candidate_store[evaluation_id] = state["candidate_metadata"].model_dump(
        mode="json"
    )
    _emit(
        config,
        {
            "type": "progress",
            "stage": "metadata_saved",
            "status": "completed",
            "message": "Metadata saved",
        },
    )
    return {"evaluation_id": evaluation_id}

# ---------------------------------------------------------------------------
# Graph assembly
# ---------------------------------------------------------------------------

tool_node = ToolNode(tools)

workflow = StateGraph(AgentState)
workflow.add_node("agent", agent_node)
workflow.add_node("tools", tool_node)
workflow.add_node("save_candidate_metadata", save_candidate_metadata)

workflow.set_entry_point("agent")
workflow.add_conditional_edges(
    "agent",
    should_continue,
    {
        "continue": "tools",
        "save": "save_candidate_metadata",
        "end": END,
    },
)

# Return the tool result to the agent so it can produce a final answer.
workflow.add_edge("tools", "agent")
workflow.add_edge("save_candidate_metadata", END)

graph = workflow.compile()
