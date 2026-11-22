from datetime import timedelta

from tests.conftest import next_weekday


def room_id(client, number: str) -> int:
    rooms = client.get("/api/rooms").json()
    return next(r["id"] for r in rooms if r["number"] == number)


def request_body(client, number="101", nights=3, guests=1, services=None, use_bonus=0, start=None):
    check_in = start or next_weekday(0)  # Monday -> no weekend nights for 3 nights
    return {
        "room_id": room_id(client, number),
        "check_in": check_in.isoformat(),
        "check_out": (check_in + timedelta(days=nights)).isoformat(),
        "guests": guests,
        "services": services or [],
        "use_bonus": use_bonus,
    }


def test_rooms_filters(client):
    all_rooms = client.get("/api/rooms").json()
    assert len(all_rooms) == 12
    lux = client.get("/api/categories").json()
    lux_id = next(c["id"] for c in lux if c["code"] == "luxury")
    rooms = client.get(f"/api/rooms?category_id={lux_id}&guests=3&sort=price_desc").json()
    assert rooms and all(r["category"]["code"] == "luxury" and r["capacity"] >= 3 for r in rooms)
    assert [r["price_per_night"] for r in rooms] == sorted((r["price_per_night"] for r in rooms), reverse=True)
    amenity_ids = [a["id"] for a in client.get("/api/amenities").json() if a["icon"] in ("jacuzzi", "kitchen")]
    rooms = client.get(f"/api/rooms?amenities={','.join(map(str, amenity_ids))}").json()
    assert [r["number"] for r in rooms] == ["303"]
    cheap = client.get("/api/rooms?min_price=1000&max_price=2000").json()
    assert all(1000 <= r["price_per_night"] <= 2000 for r in cheap)


def test_quote_anonymous_ignores_bonus(client):
    body = request_body(client, use_bonus=500)
    quote = client.post("/api/bookings/quote", json=body).json()
    assert quote["nights"] == 3
    assert quote["room_cost"] == 2700
    assert quote["bonus_used"] == 0
    assert quote["total"] == 2700
    assert quote["bonus_to_earn"] == 135


def test_create_booking_spends_bonus_and_blocks_dates(client, client_headers):
    balance_before = client.get("/api/auth/me", headers=client_headers).json()["bonus_balance"]
    services = client.get("/api/services").json()
    breakfast = next(s for s in services if s["pricing_type"] == "per_person_night")
    body = request_body(client, number="102", guests=2, services=[{"service_id": breakfast["id"], "quantity": 1}],
                        use_bonus=100)
    response = client.post("/api/bookings", json=body, headers=client_headers)
    assert response.status_code == 201, response.text
    booking = response.json()
    assert booking["status"] == "pending"
    assert booking["bonus_used"] == 100
    assert booking["services_cost"] == breakfast["price"] * 2 * 3
    assert booking["allowed_actions"] == ["cancel", "extend"]
    me = client.get("/api/auth/me", headers=client_headers).json()
    assert me["bonus_balance"] == balance_before - 100

    # same room, overlapping dates -> 409
    assert client.post("/api/bookings", json=body, headers=client_headers).status_code == 409
    booked = client.get(f"/api/rooms/{body['room_id']}/booked-dates").json()
    assert {"check_in": body["check_in"], "check_out": body["check_out"]} in booked
    # room is excluded from availability search
    free = client.get(f"/api/rooms?check_in={body['check_in']}&check_out={body['check_out']}").json()
    assert body["room_id"] not in [r["id"] for r in free]

    # cancel -> bonuses refunded
    cancelled = client.post(f"/api/bookings/{booking['id']}/cancel", headers=client_headers).json()
    assert cancelled["status"] == "cancelled"
    assert cancelled["allowed_actions"] == []
    assert client.get("/api/auth/me", headers=client_headers).json()["bonus_balance"] == balance_before
    types = [t["type"] for t in client.get("/api/users/me/bonuses", headers=client_headers).json()["transactions"]]
    assert types[:2] == ["refund", "spend"]


def test_validation_errors(client, client_headers):
    body = request_body(client, number="101", guests=3)
    response = client.post("/api/bookings", json=body, headers=client_headers)
    assert response.status_code == 400
    assert "гостей" in response.json()["detail"]
    assert client.post("/api/bookings", json=request_body(client), headers={}).status_code == 401


def test_extend_booking(client, client_headers):
    body = request_body(client, number="201", nights=2, guests=2)
    booking = client.post("/api/bookings", json=body, headers=client_headers).json()
    new_out = (next_weekday(0) + timedelta(days=7)).isoformat()
    quote = client.post(f"/api/bookings/{booking['id']}/extend/quote", json={"new_check_out": new_out},
                        headers=client_headers).json()
    assert quote["nights"] == 7
    assert quote["discount"] > 0  # long-stay discount kicks in
    extended = client.post(f"/api/bookings/{booking['id']}/extend", json={"new_check_out": new_out},
                           headers=client_headers).json()
    assert extended["check_out"] == new_out
    assert extended["total_price"] == quote["total"]
    bad = client.post(f"/api/bookings/{booking['id']}/extend", json={"new_check_out": body["check_in"]},
                      headers=client_headers)
    assert bad.status_code == 400


def test_admin_lifecycle_credits_bonus(client, client_headers, admin_headers):
    body = request_body(client, number="304", nights=2, guests=2)
    booking = client.post("/api/bookings", json=body, headers=client_headers).json()
    balance = client.get("/api/auth/me", headers=client_headers).json()["bonus_balance"]

    def act(action):
        return client.post(f"/api/admin/bookings/{booking['id']}/action", json={"action": action}, headers=admin_headers)

    assert act("complete").status_code == 409  # pending -> completed is not allowed
    assert act("confirm").json()["allowed_actions"] == ["check_in", "cancel", "extend"]
    assert act("check_in").json()["status"] == "checked_in"
    done = act("complete").json()
    assert done["status"] == "completed" and done["allowed_actions"] == []
    assert client.get("/api/auth/me", headers=client_headers).json()["bonus_balance"] == balance + booking["bonus_earned"]
    assert act("cancel").status_code == 409

    listed = client.get("/api/admin/bookings?status=completed&search=Коваленко", headers=admin_headers).json()
    assert booking["id"] in [b["id"] for b in listed]
    log = client.get("/api/admin/audit-log", headers=admin_headers).json()
    assert any(entry["booking_id"] == booking["id"] and entry["event"] == "BookingStatusChanged" for entry in log)


def test_client_cannot_see_foreign_booking(client, admin_headers):
    from tests.conftest import login

    other = login(client, "taras.boyko@gmail.com", "client123")
    mine = client.get("/api/bookings/my", headers=login(client, "client@hotel.ua", "client123")).json()
    assert client.get(f"/api/bookings/{mine[0]['id']}", headers=other).status_code == 403
    assert client.get(f"/api/bookings/{mine[0]['id']}", headers=admin_headers).status_code == 200
