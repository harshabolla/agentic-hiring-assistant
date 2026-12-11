from typing import Annotated

from langgraph.graph.message import add_messages
from typing_extensions import NotRequired, TypedDict

from agent.candidate_metadata import CandidateMetadata


class AgentState(TypedDict):
    messages: Annotated[list, add_messages]
    candidate_metadata: NotRequired[CandidateMetadata]
    evaluation_id: NotRequired[str]