from datetime import timedelta

import jwt
import pytest
from app.core.security import _encode, create_access_token, create_mcp_token
from app.db.models import Employee
from sqlalchemy import select, text

from tests.conftest import PASSWORD, SECRET_KEY

PROTECTED = [
    ("GET", "/api/v1/auth/me"), ("POST", "/api/v1/chat"), ("POST", "/api/v1/chat/stream"),
    ("GET", "/api/v1/chat/history"), ("DELETE", "/api/v1/chat/history"),
    ("GET", "/api/v1/employee/me"), ("GET", "/api/v1/employee/leave"),
    ("GET", "/api/v1/employee/assets"), ("GET", "/api/v1/tickets"), ("POST", "/api/v1/tickets"),
    ("GET", "/api/v1/tickets/INC-1001"), ("GET", "/api/v1/knowledge/documents"),
    ("GET", "/api/v1/knowledge/health"), ("GET", "/api/v1/admin/security-events"),
    ("GET", "/api/v1/admin/audit-logs"),
]  # fmt: skip


async def test_every_data_route_requires_sign_in(make_client):
    client = await make_client(login=None)
    for method, path in PROTECTED:
        body = {"json": {"message": "hi"}} if method == "POST" else {}
        response = await client.request(method, path, **body)
        assert response.status_code == 401, path
        assert response.json()["error"]["code"] == "not_authenticated"


async def test_login_sets_a_protected_cookie(make_client):
    client = await make_client(login=None)
    response = await client.post(
        "/api/v1/auth/login", json={"employee_id": "e102", "password": PASSWORD}
    )
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie
    assert (await client.get("/api/v1/auth/me")).json() == {
        "employee_id": "E102",
        "full_name": "Aarav Shah",
        "role": "employee",
    }
    await client.post("/api/v1/auth/logout")
    assert (await client.get("/api/v1/auth/me")).status_code == 401


async def test_wrong_password_and_unknown_user_look_the_same(make_client):
    client = await make_client(login=None)
    replies = [
        await client.post("/api/v1/auth/login", json={"employee_id": e, "password": "wrong"})
        for e in ("E102", "E999")
    ]
    assert [r.status_code for r in replies] == [401, 401]
    assert replies[0].json()["error"]["message"] == replies[1].json()["error"]["message"]


async def test_invalid_tokens_are_rejected(make_client, settings):
    client = await make_client(login=None)
    good = create_access_token("E102", settings)
    head, payload, signature = good.split(".")
    other = create_access_token("E103", settings).split(".")[1]
    tokens = {
        "expired": _encode(SECRET_KEY, "E102", "nexus-api", timedelta(seconds=-5)),
        "wrong key": _encode("x" * 32, "E102", "nexus-api", timedelta(minutes=5)),
        "swapped identity": f"{head}.{other}.{signature}",
        "mcp token": create_mcp_token("E102", ("employee:read",), settings),
        "unsigned": jwt.encode({"sub": "E102", "aud": "nexus-api"}, "", "none"),
    }
    for name, token in tokens.items():
        response = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 401, name
    ok = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {good}"})
    assert ok.status_code == 200


async def test_deactivated_account_loses_access_at_once(make_client, admin_session):
    client = await make_client(login="E104")
    admin_session.execute(text("UPDATE employees SET is_active = false WHERE id = 'E104'"))
    admin_session.commit()
    try:
        assert (await client.get("/api/v1/auth/me")).status_code == 401
    finally:
        admin_session.execute(text("UPDATE employees SET is_active = true WHERE id = 'E104'"))
        admin_session.commit()


async def test_admin_routes_need_the_admin_role(make_client):
    employee, admin = await make_client(login="E102"), await make_client(login="E101")
    for path in ("/api/v1/admin/security-events", "/api/v1/admin/audit-logs"):
        assert (await employee.get(path)).status_code == 403
        assert (await admin.get(path)).status_code == 200


async def test_identity_cannot_be_supplied_in_a_request(client):
    body = {"message": "How many leave days do I have left?", "employee_id": "E103"}
    assert (await client.post("/api/v1/chat", json=body)).status_code == 422
    profile = await client.get("/api/v1/employee/me", params={"employee_id": "E103"})
    assert profile.json()["employee_id"] == "E102"


async def test_conversations_and_tickets_are_private(make_client, ask):
    owner, other = await make_client(login="E102"), await make_client(login="E103")
    conversation = (await ask(owner, "What is the leave policy?"))["conversation_id"]
    intrusion = {"message": "hi", "conversation_id": conversation}
    assert (await other.post("/api/v1/chat", json=intrusion)).status_code == 404
    params = {"conversation_id": conversation}
    assert (await other.get("/api/v1/chat/history", params=params)).status_code == 404
    deleted = await other.delete("/api/v1/chat/history", params=params)
    assert deleted.json() == {"deleted": 0}
    ticket = (await owner.get("/api/v1/tickets")).json()["tickets"][0]["ticket_id"]
    assert (await owner.get(f"/api/v1/tickets/{ticket}")).status_code == 200
    assert (await other.get(f"/api/v1/tickets/{ticket}")).status_code == 404


async def test_rate_limits(make_client, settings):
    strict = settings.model_copy(
        update={"chat_rate_limit_per_minute": 2, "login_rate_limit_per_minute": 3}
    )
    client = await make_client(app_settings=strict)
    codes = [
        (await client.post("/api/v1/chat", json={"message": "hello"})).status_code for _ in range(3)
    ]
    assert codes == [200, 200, 429]
    bad = {"employee_id": "E105", "password": "wrong"}
    codes = [(await client.post("/api/v1/auth/login", json=bad)).status_code for _ in range(4)]
    assert codes == [401, 401, 401, 429]


@pytest.mark.parametrize("password", [PASSWORD])
def test_passwords_are_stored_hashed(admin_session, password):
    hashes = admin_session.scalars(select(Employee.password_hash)).all()
    assert all(h.startswith("$argon2id$") and password not in h for h in hashes)
    assert len(set(hashes)) == len(hashes)
