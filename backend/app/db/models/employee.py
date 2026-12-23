from datetime import date
from decimal import Decimal

from sqlalchemy import CheckConstraint, Date, ForeignKey, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.models.base import Base, TimestampMixin, one_of

EMPLOYEE_ROLES = ("employee", "manager", "admin")
LEAVE_TYPES = ("annual", "sick", "casual")
LEAVE_STATUSES = ("PENDING", "APPROVED", "REJECTED", "CANCELLED")
ASSET_STATUSES = ("ASSIGNED", "IN_REPAIR", "RETURNED", "RETIRED")


class Department(TimestampMixin, Base):
    __tablename__ = "departments"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(16), unique=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    location: Mapped[str] = mapped_column(String(100))


class Employee(TimestampMixin, Base):
    """Salary is deliberately not stored: this application has no use for it."""

    __tablename__ = "employees"
    __table_args__ = (
        CheckConstraint(one_of("role", EMPLOYEE_ROLES), name="role"),
        CheckConstraint("id ~ '^E[0-9]{3,6}$'", name="id_format"),
        CheckConstraint("manager_id IS NULL OR manager_id <> id", name="not_own_manager"),
    )

    id: Mapped[str] = mapped_column(String(7), primary_key=True)
    full_name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(200), unique=True)
    job_title: Mapped[str] = mapped_column(String(120))
    location: Mapped[str] = mapped_column(String(100))
    hire_date: Mapped[date] = mapped_column(Date)
    role: Mapped[str] = mapped_column(String(16), server_default="employee")
    is_active: Mapped[bool] = mapped_column(server_default="true")
    # Loaded only when asked for: the MCP role has no right to read it.
    password_hash: Mapped[str] = mapped_column(String(255), deferred=True)
    department_id: Mapped[int] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT"), index=True
    )
    manager_id: Mapped[str | None] = mapped_column(
        ForeignKey("employees.id", ondelete="SET NULL"), index=True
    )

    department: Mapped[Department] = relationship()
    manager: Mapped["Employee | None"] = relationship(remote_side="Employee.id")


class LeaveBalance(TimestampMixin, Base):
    __tablename__ = "leave_balances"
    __table_args__ = (
        UniqueConstraint("employee_id", "leave_type", "year"),
        CheckConstraint(one_of("leave_type", LEAVE_TYPES), name="leave_type"),
        CheckConstraint("used >= 0 AND used <= entitled", name="used_within_entitlement"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[str] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"))
    leave_type: Mapped[str] = mapped_column(String(16))
    year: Mapped[int]
    entitled: Mapped[Decimal] = mapped_column(Numeric(4, 1))
    used: Mapped[Decimal] = mapped_column(Numeric(4, 1), server_default="0")


class LeaveTransaction(TimestampMixin, Base):
    __tablename__ = "leave_transactions"
    __table_args__ = (
        CheckConstraint(one_of("leave_type", LEAVE_TYPES), name="leave_type"),
        CheckConstraint(one_of("status", LEAVE_STATUSES), name="status"),
        CheckConstraint("end_date >= start_date", name="date_order"),
        CheckConstraint("days > 0", name="positive_days"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[str] = mapped_column(
        ForeignKey("employees.id", ondelete="CASCADE"), index=True
    )
    leave_type: Mapped[str] = mapped_column(String(16))
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    days: Mapped[Decimal] = mapped_column(Numeric(4, 1))
    status: Mapped[str] = mapped_column(String(16))


class CompanyHoliday(TimestampMixin, Base):
    __tablename__ = "company_holidays"

    id: Mapped[int] = mapped_column(primary_key=True)
    holiday_date: Mapped[date] = mapped_column(Date, unique=True)
    name: Mapped[str] = mapped_column(String(120))
    is_optional: Mapped[bool] = mapped_column(server_default="false")


class EmployeeAsset(TimestampMixin, Base):
    __tablename__ = "employee_assets"
    __table_args__ = (CheckConstraint(one_of("status", ASSET_STATUSES), name="status"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    asset_tag: Mapped[str] = mapped_column(String(32), unique=True)
    employee_id: Mapped[str | None] = mapped_column(
        ForeignKey("employees.id", ondelete="SET NULL"), index=True
    )
    asset_type: Mapped[str] = mapped_column(String(32))
    model: Mapped[str] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(16))
    assigned_on: Mapped[date] = mapped_column(Date)
    warranty_until: Mapped[date] = mapped_column(Date)
