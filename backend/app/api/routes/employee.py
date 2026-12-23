from fastapi import APIRouter

from app.api.dependencies import ServicesDep, UserDep
from app.schemas.api import AssetListResponse, EmployeeResponse, LeaveOverviewResponse

router = APIRouter(prefix="/employee", tags=["Employee"])


@router.get("/me")
async def profile(user: UserDep, services: ServicesDep) -> EmployeeResponse:
    return await services.employees.profile(user.employee_id)


@router.get("/leave")
async def leave(user: UserDep, services: ServicesDep) -> LeaveOverviewResponse:
    return await services.employees.leave(user.employee_id)


@router.get("/assets")
async def assets(user: UserDep, services: ServicesDep) -> AssetListResponse:
    return await services.employees.assets(user.employee_id)
