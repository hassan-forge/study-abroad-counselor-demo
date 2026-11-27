import operator
from typing import Annotated, TypedDict


class CounselorState(TypedDict, total=False):
    """Everything the graph knows about one conversation.

    The checkpointer stores this per session, so the profile and the lead
    status carry over from one message to the next.
    """

    session_id: str
    # Appended to on every turn: the user message comes in, the reply goes out.
    messages: Annotated[list[dict], operator.add]
    # Replaced on every turn by the node that owns it.
    profile: dict
    intent: str
    wants_to_apply: bool
    hits: list[dict]
    reply: str
    lead: dict
    handed_off: bool
