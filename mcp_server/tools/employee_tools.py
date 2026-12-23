"""Employee and asset tools (read-only). Every query filters on the verified employee ID."""

from typing import Annotated

from app.db.models import Employee, EmployeeAsset
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session


class DepartmentInfo(BaseModel):
    code: str
    name: str
    location: str


class EmployeeProfile(BaseModel):
    employee_id: str
    full_name: str
    email: str
    job_title: str
    department: str
    location: str
    hire_date: str
    role: str


class ManagerInfo(BaseModel):
    has_manager: bool
    full_name: str | None = None
    job_title: str | None = None
    email: str | None = None


class Asset(BaseModel):
    asset_tag: str
    asset_type: str
    model: str
    status: str
    assigned_on: str
    warranty_until: str


class AssetList(BaseModel):
    count: int
    assets: list[Asset]


def _employee(session: Session, employee_id: str) -> Employee:
    employee = session.get(Employee, employee_id)
    if employee is None:
        raise ToolError("Employee record not found.")
    return employee


def _asset(row: EmployeeAsset) -> Asset:
    return Asset(
        asset_tag=row.asset_tag,
        asset_type=row.asset_type,
        model=row.model,
        status=row.status,
        assigned_on=row.assigned_on.isoformat(),
        warranty_until=row.warranty_until.isoformat(),
    )


def get_employee_profile(session: Session, employee_id: str) -> EmployeeProfile:
    """Get the signed-in employee's own profile: name, job title, department, location and
    hire date."""
    e = _employee(session, employee_id)
    return EmployeeProfile(
        employee_id=e.id,
        full_name=e.full_name,
        email=e.email,
        job_title=e.job_title,
        department=e.department.name,
        location=e.location,
        hire_date=e.hire_date.isoformat(),
        role=e.role,
    )


def get_employee_department(session: Session, employee_id: str) -> DepartmentInfo:
    """Get the signed-in employee's department."""
    d = _employee(session, employee_id).department
    return DepartmentInfo(code=d.code, name=d.name, location=d.location)


def get_employee_manager(session: Session, employee_id: str) -> ManagerInfo:
    """Get the name, title and work contact of the signed-in employee's reporting manager."""
    manager = _employee(session, employee_id).manager
    if manager is None:
        return ManagerInfo(has_manager=False)
    return ManagerInfo(
        has_manager=True,
        full_name=manager.full_name,
        job_title=manager.job_title,
        email=manager.email,
    )


def get_assigned_assets(session: Session, employee_id: str) -> AssetList:
    """List the IT devices assigned to the signed-in employee: laptops, monitors, phones."""
    rows = session.scalars(
        select(EmployeeAsset)
        .where(EmployeeAsset.employee_id == employee_id)
        .order_by(EmployeeAsset.id)
    ).all()
    return AssetList(count=len(rows), assets=[_asset(r) for r in rows])


def get_asset_status(
    session: Session,
    employee_id: str,
    asset_tag: Annotated[
        str, Field(pattern=r"^NX-[A-Z]{2}-\d{4}$", description="Asset tag, e.g. NX-LT-1042")
    ],
) -> Asset:
    """Get status and warranty of one device assigned to the signed-in employee."""
    row = session.scalar(
        select(EmployeeAsset).where(
            EmployeeAsset.asset_tag == asset_tag, EmployeeAsset.employee_id == employee_id
        )
    )
    if row is None:
        # Same answer for "doesn't exist" and "belongs to someone else".
        raise ToolError("No asset with that tag is assigned to you.")
    return _asset(row)
