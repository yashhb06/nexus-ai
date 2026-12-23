"""Load synthetic demonstration data. Safe to run repeatedly: existing data is kept.

All people are fictional. Passwords come from DEMO_PASSWORD.
"""

import os
from datetime import UTC, date, datetime, timedelta

import _paths
from app.core.security import hash_password
from app.db.models import (
    CompanyHoliday,
    Department,
    Employee,
    EmployeeAsset,
    LeaveBalance,
    LeaveTransaction,
    SupportTicket,
)
from dotenv import load_dotenv
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

DEPARTMENTS = [
    ("HR", "Human Resources", "Pune"),
    ("ENG", "Engineering", "Bengaluru"),
    ("IT", "IT Operations", "Pune"),
    ("FIN", "Finance", "Mumbai"),
]
# id, name, title, department, location, hired, role, manager
EMPLOYEES = [
    ("E101", "Meera Kulkarni", "Head of HR", "HR", "Pune", date(2017, 4, 3), "admin", None),
    ("E103", "Daniel Fernandes", "Engineering Manager", "ENG", "Bengaluru", date(2018, 8, 20),
     "manager", None),
    ("E102", "Aarav Shah", "Software Engineer", "ENG", "Bengaluru", date(2022, 6, 13),
     "employee", "E103"),
    ("E104", "Sana Qureshi", "IT Support Specialist", "IT", "Pune", date(2021, 1, 11),
     "employee", "E101"),
    ("E105", "Kabir Nair", "Financial Analyst", "FIN", "Mumbai", date(2023, 9, 4),
     "employee", "E101"),
]  # fmt: skip
ENTITLEMENT = {"annual": 18, "sick": 10, "casual": 6}
# Leave taken this year, as (type, month, first day, last day, days). Balances are derived from
# these, so history and balance always agree. E102: 18-6=12 annual, 10-2=8 sick, 6-2=4 casual,
# 24 days in total.
LEAVE_TAKEN = {
    "E101": [("annual", 5, 4, 8, 5), ("casual", 8, 14, 14, 1)],
    "E102": [("annual", 2, 9, 12, 4), ("casual", 3, 16, 17, 2), ("sick", 6, 22, 23, 2),
             ("annual", 9, 7, 8, 2)],
    "E103": [("annual", 4, 13, 17, 5), ("annual", 10, 5, 9, 5), ("sick", 7, 1, 1, 1)],
    "E104": [("sick", 1, 19, 21, 3), ("annual", 6, 8, 10, 3)],
    "E105": [("casual", 2, 2, 3, 2), ("annual", 7, 20, 24, 5), ("sick", 11, 12, 12, 1)],
}  # fmt: skip
# Fixed-date holidays only; a real calendar would also carry lunar festivals.
HOLIDAYS = [
    (1, 1, "New Year's Day", False),
    (1, 26, "Republic Day", False),
    (4, 14, "Founders' Day", True),
    (5, 1, "Labour Day", False),
    (8, 15, "Independence Day", False),
    (10, 2, "Gandhi Jayanti", False),
    (12, 25, "Christmas Day", False),
    (12, 31, "Year-End Closure", True),
]
ASSETS = [
    ("NX-LT-1041", "E101", "Laptop", "Apple MacBook Air 13 M3", date(2024, 5, 6), 2027),
    ("NX-LT-1042", "E102", "Laptop", "Dell Latitude 7450", date(2024, 7, 15), 2027),
    ("NX-MN-2042", "E102", "Monitor", "Dell UltraSharp U2723QE", date(2024, 7, 15), 2027),
    ("NX-LT-1043", "E103", "Laptop", "Apple MacBook Pro 14 M3", date(2024, 2, 1), 2027),
    ("NX-LT-1044", "E104", "Laptop", "Lenovo ThinkPad T14 Gen 5", date(2024, 9, 9), 2027),
    ("NX-PH-3044", "E104", "Phone", "Google Pixel 8a", date(2024, 9, 9), 2026),
    ("NX-LT-1045", "E105", "Laptop", "HP EliteBook 840 G11", date(2024, 11, 18), 2027),
]
TICKETS = [
    ("E102", "SOFTWARE", "Install request: Docker Desktop",
     "Needed for local service testing on the payments project.", "LOW", "RESOLVED"),
    ("E102", "NETWORK", "VPN disconnects every few minutes",
     "The VPN client drops the connection when working from home.", "MEDIUM", "IN_PROGRESS"),
    ("E105", "PAYROLL", "Question about reimbursement line",
     "The reimbursement line on the latest payslip needs clarification.", "LOW", "OPEN"),
]  # fmt: skip


def seed(session: Session, password: str) -> bool:
    """Return False if the database already holds employees."""
    if session.scalar(select(Employee.id).limit(1)):
        return False
    year = date.today().year

    departments = {c: Department(code=c, name=n, location=loc) for c, n, loc in DEPARTMENTS}
    session.add_all(departments.values())
    session.flush()

    for eid, name, title, dept, location, hired, role, manager in EMPLOYEES:
        session.add(
            Employee(
                id=eid,
                full_name=name,
                email=f"{name.lower().replace(' ', '.')}@nexus-demo.example",
                job_title=title,
                department_id=departments[dept].id,
                location=location,
                hire_date=hired,
                role=role,
                manager_id=manager,
                password_hash=hash_password(password),
            )
        )
        session.flush()  # managers are listed before their reports

    for eid, taken in LEAVE_TAKEN.items():
        for leave_type, entitled in ENTITLEMENT.items():
            used = sum(days for kind, *_, days in taken if kind == leave_type)
            session.add(
                LeaveBalance(
                    employee_id=eid, leave_type=leave_type, year=year, entitled=entitled, used=used
                )
            )
        for leave_type, month, first, last, days in taken:
            session.add(
                LeaveTransaction(
                    employee_id=eid,
                    leave_type=leave_type,
                    start_date=date(year, month, first),
                    end_date=date(year, month, last),
                    days=days,
                    status="APPROVED",
                )
            )

    for y in (year, year + 1):
        for month, day, name, optional in HOLIDAYS:
            session.add(
                CompanyHoliday(holiday_date=date(y, month, day), name=name, is_optional=optional)
            )
    for tag, eid, kind, model, assigned, warranty_year in ASSETS:
        session.add(
            EmployeeAsset(
                asset_tag=tag,
                employee_id=eid,
                asset_type=kind,
                model=model,
                status="ASSIGNED",
                assigned_on=assigned,
                warranty_until=assigned.replace(year=warranty_year),
            )
        )
    now = datetime.now(UTC)
    for days_ago, ticket in zip((21, 4, 2), TICKETS, strict=True):
        eid, category, subject, description, priority, status = ticket
        session.add(
            SupportTicket(
                employee_id=eid,
                category=category,
                subject=subject,
                description=description,
                priority=priority,
                status=status,
                created_at=now - timedelta(days=days_ago),
            )
        )
        session.flush()
    return True


def main() -> None:
    load_dotenv(_paths.ROOT / ".env")
    password = os.environ.get("DEMO_PASSWORD", "")
    if len(password) < 8:
        raise SystemExit("Set DEMO_PASSWORD (at least 8 characters) before seeding")
    engine = create_engine(os.environ["ADMIN_DATABASE_URL"])
    with Session(engine) as session, session.begin():
        created = seed(session, password)
    engine.dispose()
    print("Demo data loaded." if created else "Employees already exist; nothing changed.")


if __name__ == "__main__":
    main()
