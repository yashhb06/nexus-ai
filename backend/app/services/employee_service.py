"""Dashboard data. Uses the same MCP tools and authorization as the agent."""

from app.schemas.api import (
    AssetListResponse,
    EmployeeResponse,
    LeaveOverviewResponse,
)
from app.services.mcp_client import MCPGateway


class EmployeeService:
    def __init__(self, mcp: MCPGateway) -> None:
        self._mcp = mcp

    async def profile(self, employee_id: str) -> EmployeeResponse:
        async with self._mcp.session(employee_id) as session:
            profile = await session.call("get_employee_profile")
            manager = await session.call("get_employee_manager")
        return EmployeeResponse.model_validate({**profile, "manager": manager})

    async def leave(self, employee_id: str) -> LeaveOverviewResponse:
        async with self._mcp.session(employee_id) as session:
            balance = await session.call("get_leave_balance")
            history = await session.call("get_leave_history", {"limit": 50})
            calendar = await session.call("get_holiday_calendar")
        return LeaveOverviewResponse.model_validate(
            {
                "balance": balance,
                "history": history["records"],
                "holidays": calendar["holidays"],
            }
        )

    async def assets(self, employee_id: str) -> AssetListResponse:
        result = await self._mcp.call(employee_id, "get_assigned_assets")
        return AssetListResponse.model_validate(result)
