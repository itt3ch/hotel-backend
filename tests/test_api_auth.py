from tests.conftest import login


def test_register_login_and_me(client):
    response = client.post(
        "/api/auth/register",
        json={"email": "new.guest@gmail.com", "password": "secret12", "full_name": "Новий Гість", "phone": "+380501112233"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["user"]["role"] == "client"
    assert body["user"]["bonus_balance"] == 0

    headers = login(client, "new.guest@gmail.com", "secret12")
    me = client.get("/api/auth/me", headers=headers).json()
    assert me["full_name"] == "Новий Гість"


def test_duplicate_email_is_conflict(client):
    response = client.post(
        "/api/auth/register", json={"email": "client@hotel.ua", "password": "secret12", "full_name": "Дубль"}
    )
    assert response.status_code == 409
    assert "detail" in response.json()


def test_wrong_password_is_unauthorized(client):
    response = client.post("/api/auth/login", json={"email": "client@hotel.ua", "password": "nope"})
    assert response.status_code == 401
    assert response.json()["detail"] == "Невірний email або пароль"


def test_protected_routes_require_token(client):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/bookings/my", headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_admin_routes_forbidden_for_clients(client, client_headers, admin_headers):
    assert client.get("/api/admin/dashboard", headers=client_headers).status_code == 403
    assert client.get("/api/admin/dashboard", headers=admin_headers).status_code == 200


def test_update_profile_and_bonuses(client, client_headers):
    updated = client.put("/api/users/me", json={"phone": "+380990000000"}, headers=client_headers).json()
    assert updated["phone"] == "+380990000000"
    bonuses = client.get("/api/users/me/bonuses", headers=client_headers).json()
    assert bonuses["balance"] == sum(t["amount"] for t in bonuses["transactions"])
    assert bonuses["balance"] == updated["bonus_balance"]
