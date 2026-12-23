"""Leave and holiday tools (read-only)."""

from datetime import date
from typing import Annotated

from app.db.models import CompanyHoliday, LeaveBalance, LeaveTransaction
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel, Field
from sqlalchemy import extract, select
from sqlalchemy.orm import Session


class LeaveTypeBalance(BaseModel):
    leave_type: str
    entitled: float
    used: float
    remaining: float


class LeaveBalanceResult(BaseModel):
    employee_id: str
    year: int
    annual_leave_remaining: float
    sick_leave_remaining: float
    casual_leave_remaining: float
    total_leave_remaining: float
    breakdown: list[LeaveTypeBalance]


class LeaveRecord(BaseModel):
    leave_type: str
    start_date: str
    end_date: str
    days: float
    status: str


class LeaveHistory(BaseModel):
    count: int
    records: list[LeaveRecord]


class Holiday(BaseModel):
    date: str
    weekday: str
    name: str
    optional: bool


class HolidayCalendar(BaseModel):
    year: int
    count: int
    holidays: list[Holiday]


def get_leave_balance(session: Session, employee_id: str) -> LeaveBalanceResult:
    """Get the signed-in employee's remaining annual, sick, casual and total leave days."""
    rows = session.scalars(
        select(LeaveBalance)
        .where(LeaveBalance.employee_id == employee_id, LeaveBalance.year <= date.today().year)
        .order_by(LeaveBalance.year.desc(), LeaveBalance.id)
    ).all()
    if not rows:
        raise ToolError("No leave balance is recorded for you.")
    year = rows[0].year
    breakdown = [
        LeaveTypeBalance(
            leave_type=r.leave_type,
            entitled=float(r.entitled),
            used=float(r.used),
            remaining=float(r.entitled - r.used),
        )
        for r in rows
        if r.year == year
    ]
    remaining = {b.leave_type: b.remaining for b in breakdown}
    return LeaveBalanceResult(
        employee_id=employee_id,
        year=year,
        annual_leave_remaining=remaining.get("annual", 0),
        sick_leave_remaining=remaining.get("sick", 0),
        casual_leave_remaining=remaining.get("casual", 0),
        total_leave_remaining=sum(remaining.values()),
        breakdown=breakdown,
    )


def get_leave_history(
    session: Session,
    employee_id: str,
    limit: Annotated[int, Field(ge=1, le=50, description="Maximum records to return")] = 20,
) -> LeaveHistory:
    """List leave the signed-in employee has taken or requested, newest first."""
    rows = session.scalars(
        select(LeaveTransaction)
        .where(LeaveTransaction.employee_id == employee_id)
        .order_by(LeaveTransaction.start_date.desc())
        .limit(limit)
    ).all()
    return LeaveHistory(
        count=len(rows),
        records=[
            LeaveRecord(
                leave_type=r.leave_type,
                start_date=r.start_date.isoformat(),
                end_date=r.end_date.isoformat(),
                days=float(r.days),
                status=r.status,
            )
            for r in rows
        ],
    )


def get_holiday_calendar(
    session: Session,
    employee_id: str,
    year: Annotated[
        int | None, Field(ge=2000, le=2100, description="Calendar year; omit for this year")
    ] = None,
) -> HolidayCalendar:
    """List company holidays for a year (default: the current year)."""
    year = year or date.today().year
    rows = session.scalars(
        select(CompanyHoliday)
        .where(extract("year", CompanyHoliday.holiday_date) == year)
        .order_by(CompanyHoliday.holiday_date)
    ).all()
    return HolidayCalendar(
        year=year,
        count=len(rows),
        holidays=[
            Holiday(
                date=r.holiday_date.isoformat(),
                weekday=r.holiday_date.strftime("%A"),
                name=r.name,
                optional=r.is_optional,
            )
            for r in rows
        ],
    )
