"""
Wires together the notes-generation pipeline as a LangGraph StateGraph.

Flow:
    plan_queries -> web_search -> scrape -> index -> retrieve -> generate
                                                                     |
                                                          grounding_check -> finalize -> END
    (any stage can short-circuit to insufficient_data_node -> END if evidence is too weak)
"""
from langgraph.graph import StateGraph, END

from notes_agent.notes_agent.agent.state import NotesState
from notes_agent.notes_agent.agent.nodes import (
    plan_queries_node, web_search_node, scrape_node, index_node, retrieve_node,
    generate_node, grounding_check_node, finalize_node, insufficient_data_node,
)


def _route_on_status(state: NotesState) -> str:
    """After any gated node, continue normally unless status flipped to insufficient_data."""
    if state.get("status") == "insufficient_data":
        return "insufficient"
    return "continue"


def build_graph():
    graph = StateGraph(NotesState)

    graph.add_node("plan_queries", plan_queries_node)
    graph.add_node("web_search", web_search_node)
    graph.add_node("scrape", scrape_node)
    graph.add_node("index", index_node)
    graph.add_node("retrieve", retrieve_node)
    graph.add_node("generate", generate_node)
    graph.add_node("grounding_check", grounding_check_node)
    graph.add_node("finalize", finalize_node)
    graph.add_node("insufficient_data", insufficient_data_node)

    graph.set_entry_point("plan_queries")
    graph.add_edge("plan_queries", "web_search")

    graph.add_conditional_edges(
        "web_search", _route_on_status, {"continue": "scrape", "insufficient": "insufficient_data"}
    )
    graph.add_conditional_edges(
        "scrape", _route_on_status, {"continue": "index", "insufficient": "insufficient_data"}
    )
    graph.add_conditional_edges(
        "index", _route_on_status, {"continue": "retrieve", "insufficient": "insufficient_data"}
    )
    graph.add_conditional_edges(
        "retrieve", _route_on_status, {"continue": "generate", "insufficient": "insufficient_data"}
    )
    graph.add_conditional_edges(
        "generate", _route_on_status, {"continue": "grounding_check", "insufficient": "insufficient_data"}
    )

    graph.add_edge("grounding_check", "finalize")
    graph.add_edge("finalize", END)
    graph.add_edge("insufficient_data", END)

    return graph.compile()

