import uuid

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app import crud
from app.models import Role, UserCreate

API = "/api/v1"
PASSWORD = "Synthetic-test-password!"


def account(client: TestClient, db: Session, role: Role):
    user = crud.create_user(
        session=db,
        user_create=UserCreate(
            email=f"{uuid.uuid4()}@example.com", password=PASSWORD, role=role
        ),
    )
    login = client.post(
        f"{API}/login/access-token", data={"username": user.email, "password": PASSWORD}
    )
    assert login.status_code == 200
    return user, {"Authorization": f"Bearer {login.json()['access_token']}"}


@pytest.mark.parametrize("role", list(Role))
def test_access_matrix(client: TestClient, db: Session, role: Role):
    user, headers = account(client, db, role)
    other, _ = account(client, db, Role.member)
    can_read = role in (Role.admin, Role.manager)
    assert client.get(f"{API}/users/", headers=headers).status_code == (
        200 if can_read else 403
    )
    assert client.get(f"{API}/users/{other.id}", headers=headers).status_code == (
        200 if can_read else 403
    )
    assert client.get(f"{API}/metrics/", headers=headers).status_code == (
        200 if can_read else 403
    )
    assert client.get(f"{API}/users/me", headers=headers).json()["role"] == role
    assert (
        client.patch(
            f"{API}/users/me", headers=headers, json={"full_name": "Updated"}
        ).status_code
        == 200
    )
    expected = 200 if role == Role.admin else 403
    assert (
        client.patch(
            f"{API}/users/{other.id}", headers=headers, json={"role": "manager"}
        ).status_code
        == expected
    )
    assert (
        client.patch(
            f"{API}/users/{other.id}", headers=headers, json={"is_active": False}
        ).status_code
        == expected
    )
    assert (
        client.post(
            f"{API}/users/",
            headers=headers,
            json={
                "email": f"{uuid.uuid4()}@example.com",
                "password": PASSWORD,
                "role": "admin",
            },
        ).status_code
        == expected
    )
    assert (
        client.delete(f"{API}/users/{other.id}", headers=headers).status_code
        == expected
    )
    # The existing items feature remains usable by every role.
    item = client.post(f"{API}/items/", headers=headers, json={"title": "Owned item"})
    assert item.status_code == 200
    assert item.json()["owner_id"] == str(user.id)
    assert (
        client.get(f"{API}/items/{item.json()['id']}", headers=headers).status_code
        == 200
    )


@pytest.mark.parametrize(
    "field,value", [("role", "admin"), ("is_superuser", True), ("is_active", False)]
)
def test_unprivileged_inputs_reject_access_fields(
    client: TestClient, db: Session, field, value
):
    _, headers = account(client, db, Role.member)
    assert (
        client.patch(
            f"{API}/users/me", headers=headers, json={field: value}
        ).status_code
        == 422
    )
    assert (
        client.post(
            f"{API}/users/signup",
            json={
                "email": f"{uuid.uuid4()}@example.com",
                "password": PASSWORD,
                field: value,
            },
        ).status_code
        == 422
    )
    assert client.get(f"{API}/users/me", headers=headers).json()["role"] == "member"


def test_signup_defaults_to_member(client: TestClient):
    response = client.post(
        f"{API}/users/signup",
        json={"email": f"{uuid.uuid4()}@example.com", "password": PASSWORD},
    )
    assert response.status_code == 200
    assert response.json()["role"] == "member"
    assert response.json()["is_superuser"] is False


def test_access_changes_apply_to_same_token(client: TestClient, db: Session):
    _, admin_headers = account(client, db, Role.admin)
    user, headers = account(client, db, Role.member)
    for role, expected in [
        ("manager", 200),
        ("admin", 200),
        ("manager", 200),
        ("member", 403),
    ]:
        response = client.patch(
            f"{API}/users/{user.id}", headers=admin_headers, json={"role": role}
        )
        assert response.status_code == 200
        assert response.json()["is_superuser"] == (role == "admin")
        assert client.get(f"{API}/users/", headers=headers).status_code == expected
        assert client.get(f"{API}/metrics/", headers=headers).status_code == expected
        # Managers must not retain admin mutations when using an old token.
        expected_write = 200 if role == "admin" else 403
        assert (
            client.patch(
                f"{API}/users/{user.id}",
                headers=headers,
                json={"full_name": "Via admin route"},
            ).status_code
            == expected_write
        )
    assert (
        client.patch(
            f"{API}/users/{user.id}", headers=admin_headers, json={"is_active": False}
        ).status_code
        == 200
    )
    assert client.get(f"{API}/users/me", headers=headers).status_code == 400
    assert (
        client.post(
            f"{API}/items/", headers=headers, json={"title": "Denied"}
        ).status_code
        == 400
    )


def test_legacy_admin_flag_and_conflicting_input(client: TestClient, db: Session):
    _, headers = account(client, db, Role.admin)
    user, _ = account(client, db, Role.member)
    response = client.patch(
        f"{API}/users/{user.id}", headers=headers, json={"is_superuser": True}
    )
    assert response.json()["role"] == "admin"
    for body in [
        {"role": "member", "is_superuser": True},
        {"role": None},
        {"role": "unknown"},
        {"is_superuser": None},
        {"is_active": None},
    ]:
        assert (
            client.patch(
                f"{API}/users/{user.id}", headers=headers, json=body
            ).status_code
            == 422
        )
    assert (
        client.get(f"{API}/users/{user.id}", headers=headers).json()["role"] == "admin"
    )


def test_anonymous_access_denied(client: TestClient):
    for path in ["/users/", "/users/me", "/metrics/"]:
        assert client.get(f"{API}{path}").status_code == 401


def test_legacy_false_preserves_manager_but_demotes_admin(
    client: TestClient, db: Session
):
    _, headers = account(client, db, Role.admin)
    for role, expected in [(Role.manager, "manager"), (Role.admin, "member")]:
        user, token = account(client, db, role)
        response = client.patch(
            f"{API}/users/{user.id}",
            headers=headers,
            json={"full_name": "Legacy edit", "is_superuser": False},
        )
        assert response.status_code == 200
        assert response.json()["role"] == expected
        assert client.get(f"{API}/users/", headers=token).status_code == (
            200 if expected == "manager" else 403
        )
