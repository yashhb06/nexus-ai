"""The LangGraph workflow.

input_validation -> injection_detection -> pii_input -> scope_classification
  -> intent_classification -> (rag_retrieval | mcp_tools | ticket_workflow)
  -> response_generation -> output_validation -> pii_redaction -> final_response

Every security node comes before retrieval and tools. A blocked request jumps to pii_redaction,
so no path leads from a refusal to a database tool.
"""

from langgraph.graph import END, START, StateGraph

from app.agent.nodes import AgentNodes
from app.agent.routing import EXIT, after_intent, after_retrieval, continue_or_exit
from app.agent.state import AgentState


def build_graph(nodes: AgentNodes):
    graph = StateGraph(AgentState)
    for name in (
        "input_validation",
        "injection_detection",
        "pii_input",
        "scope_classification",
        "intent_classification",
        "rag_retrieval",
        "mcp_tools",
        "ticket_workflow",
        "response_generation",
        "output_validation",
        "pii_redaction",
        "final_response",
    ):
        graph.add_node(name, nodes.traced(name))

    graph.add_edge(START, "input_validation")
    for source, target in (
        ("input_validation", "injection_detection"),
        ("injection_detection", "pii_input"),
        ("pii_input", "scope_classification"),
        ("scope_classification", "intent_classification"),
        ("mcp_tools", "response_generation"),
        ("response_generation", "output_validation"),
    ):
        graph.add_conditional_edges(source, continue_or_exit(target), [target, EXIT])
    graph.add_conditional_edges(
        "intent_classification",
        after_intent,
        ["rag_retrieval", "mcp_tools", "ticket_workflow", EXIT],
    )
    graph.add_conditional_edges(
        "rag_retrieval", after_retrieval, ["mcp_tools", "response_generation", EXIT]
    )
    graph.add_edge("ticket_workflow", "pii_redaction")
    graph.add_edge("output_validation", "pii_redaction")
    graph.add_edge("pii_redaction", "final_response")
    graph.add_edge("final_response", END)
    return graph.compile()
