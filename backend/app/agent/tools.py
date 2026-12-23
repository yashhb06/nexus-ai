"""Which MCP tools the LLM may call.

create_support_ticket is absent on purpose. The LLM can't call it; only the ticket workflow
can, after the user confirms a draft.
"""

LLM_TOOLS = frozenset(
    {
        "get_employee_profile",
        "get_employee_department",
        "get_employee_manager",
        "get_leave_balance",
        "get_leave_history",
        "get_holiday_calendar",
        "get_assigned_assets",
        "get_asset_status",
        "get_open_it_tickets",
        "get_ticket_history",
    }
)
CREATE_TICKET_TOOL = "create_support_ticket"
