"""Wire the agents into a LangGraph state graph.

    START ─┬─> extract_profile ─┐
           └─> classify_intent ─┴─> route ─┬─> retrieve ─> answer ─┐
                                           └─> direct_reply ───────┴─> qualify
    qualify ─┬─> handoff ─> finish ─> END
             └─────────────> finish ─> END

Profile extraction and intent classification are independent, so they run in
parallel and the turn costs one model round trip instead of two.
"""

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph

from app.agents.nodes import CounselorAgents
from app.agents.state import CounselorState


def build_graph(agents: CounselorAgents, checkpointer: BaseCheckpointSaver | None = None):
    graph = StateGraph(CounselorState)

    graph.add_node("extract_profile", agents.extract_profile)
    graph.add_node("classify_intent", agents.classify_intent)
    graph.add_node("route", lambda state: {})  # join point for the parallel branches
    graph.add_node("retrieve", agents.retrieve)
    graph.add_node("answer", agents.answer)
    graph.add_node("direct_reply", agents.direct_reply)
    graph.add_node("qualify", agents.qualify)
    graph.add_node("handoff", agents.handoff)
    graph.add_node("finish", agents.finish)

    graph.add_edge(START, "extract_profile")
    graph.add_edge(START, "classify_intent")
    graph.add_edge(["extract_profile", "classify_intent"], "route")
    graph.add_conditional_edges("route", agents.route, ["retrieve", "direct_reply"])
    graph.add_edge("retrieve", "answer")
    graph.add_edge("answer", "qualify")
    graph.add_edge("direct_reply", "qualify")
    graph.add_conditional_edges("qualify", agents.should_hand_off, ["handoff", "finish"])
    graph.add_edge("handoff", "finish")
    graph.add_edge("finish", END)

    # In-memory checkpoints are fine for a demo. In production, swap in a
    # persistent saver (for example the Postgres one) so sessions survive restarts.
    return graph.compile(checkpointer=checkpointer or InMemorySaver())
