"""Conditional edges. A set `outcome` means the request is decided: go straight to the exit."""

from app.agent.state import AgentState

EXIT = "pii_redaction"


def continue_or_exit(next_node: str):
    def route(state: AgentState) -> str:
        return EXIT if state.get("outcome") else next_node

    route.__name__ = f"continue_to_{next_node}"
    return route


def after_intent(state: AgentState) -> str:
    if state.get("outcome"):
        return EXIT
    if state["intent"] == "CREATE_TICKET":
        return "ticket_workflow"
    if state["analysis"].needs_policy_search:
        return "rag_retrieval"
    return "mcp_tools"


def after_retrieval(state: AgentState) -> str:
    if state.get("outcome"):
        return EXIT
    return "mcp_tools" if state["analysis"].needs_employee_data else "response_generation"
