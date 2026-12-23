import asyncio

from fastapi import APIRouter, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import undefer

from app.api.dependencies import SESSION_COOKIE, ServicesDep, UserDep
from app.core.exceptions import AuthenticationError
from app.core.security import create_access_token, verify_password
from app.db.models import Employee
from app.schemas.api import CurrentUser, LoginRequest, LoginResponse

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/login")
async def login(
    body: LoginRequest, request: Request, response: Response, services: ServicesDep
) -> LoginResponse:
    """Sign in. Sets an HttpOnly cookie for browsers and returns the token for API clients."""
    settings = services.settings
    address = request.client.host if request.client else "unknown"
    services.limiter.check(
        f"login:{address}:{body.employee_id}", settings.login_rate_limit_per_minute
    )

    def authenticate() -> Employee | None:
        with services.database.session() as session:
            employee = session.scalar(
                select(Employee)
                .where(Employee.id == body.employee_id)
                .options(undefer(Employee.password_hash))
            )
        # Always hash, so timing doesn't reveal which IDs exist.
        valid = verify_password(body.password, employee.password_hash if employee else None)
        return employee if employee and valid and employee.is_active else None

    employee = await asyncio.to_thread(authenticate)
    if employee is None:
        await services.events.record("login_failed", "low", employee_id=body.employee_id)
        raise AuthenticationError("Employee ID or password is incorrect.")

    token = create_access_token(employee.id, settings)
    lifetime = settings.access_token_expire_minutes * 60
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=lifetime,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="strict",
        path="/",
    )
    await services.events.audit("auth.login", "success", employee.id)
    return LoginResponse(
        access_token=token,
        expires_in=lifetime,
        user=CurrentUser(employee_id=employee.id, full_name=employee.full_name, role=employee.role),
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(response: Response) -> None:
    response.delete_cookie(SESSION_COOKIE, path="/", httponly=True, samesite="strict")


@router.get("/me")
async def me(user: UserDep) -> CurrentUser:
    return user
