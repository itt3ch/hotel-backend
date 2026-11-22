from datetime import date


def test_dashboard(client, admin_headers):
    data = client.get("/api/admin/dashboard", headers=admin_headers).json()
    assert data["rooms_total"] == 12
    assert data["rooms_occupied_today"] >= 2  # seeded checked-in bookings
    assert data["clients_total"] == 7
    assert data["bookings_pending"] >= 1


def test_revenue_report(client, admin_headers):
    year = date.today().year
    report = client.get(f"/api/admin/reports/revenue?year={year}", headers=admin_headers).json()
    assert report["year"] == year
    assert len(report["months"]) == 12
    assert report["months"][0]["label"] == "Січень"
    assert report["total"] == round(sum(m["revenue"] for m in report["months"]), 2)
    assert report["bookings"] == sum(m["bookings"] for m in report["months"]) > 0


def test_occupancy_report_defaults_to_current_month(client, admin_headers):
    report = client.get("/api/admin/reports/occupancy", headers=admin_headers).json()
    assert date.fromisoformat(report["date_from"]).day == 1
    assert report["total_rooms"] == 12
    assert 0 < report["occupancy_percent"] <= 100
    assert len(report["by_room"]) == 12
    assert {c["category"] for c in report["by_category"]} == {"Економ", "Стандарт", "Люкс"}
    bad = client.get("/api/admin/reports/occupancy?date_from=2026-05-10&date_to=2026-05-01", headers=admin_headers)
    assert bad.status_code == 400


def test_category_popularity_and_regular_customers(client, admin_headers):
    popularity = client.get("/api/admin/reports/category-popularity", headers=admin_headers).json()
    assert round(sum(i["share_percent"] for i in popularity["items"])) == 100
    regular = client.get("/api/admin/reports/regular-customers", headers=admin_headers).json()
    assert regular["items"] and all(i["bookings"] >= 2 for i in regular["items"])
    assert "client@hotel.ua" in [i["email"] for i in regular["items"]]


def test_admin_room_crud_and_settings(client, admin_headers):
    category_id = client.get("/api/admin/categories", headers=admin_headers).json()[0]["id"]
    payload = {
        "number": "401", "title": "Новий номер", "description": "Опис", "category_id": category_id,
        "price_per_night": 1500, "capacity": 2, "floor": 4, "area": 20, "is_active": True, "amenity_ids": [1, 2],
    }
    room = client.post("/api/admin/rooms", json=payload, headers=admin_headers).json()
    assert room["number"] == "401" and len(room["amenities"]) == 2
    assert client.post("/api/admin/rooms", json=payload, headers=admin_headers).status_code == 409
    photo = client.post(f"/api/admin/rooms/{room['id']}/photos/url", json={"url": "https://example.com/a.jpg"},
                        headers=admin_headers).json()
    uploaded = client.post(f"/api/admin/rooms/{room['id']}/photos", files={"file": ("x.png", b"\x89PNG data", "image/png")},
                           headers=admin_headers)
    assert uploaded.status_code == 201 and uploaded.json()["url"].startswith("/static/uploads/")
    assert client.delete(f"/api/admin/photos/{photo['id']}", headers=admin_headers).status_code == 204
    assert client.delete(f"/api/admin/rooms/{room['id']}", headers=admin_headers).status_code == 204
    assert client.delete(f"/api/admin/categories/{category_id}", headers=admin_headers).status_code == 409

    settings = client.get("/api/admin/settings", headers=admin_headers).json()
    settings["weekend_markup_percent"] = 0
    assert client.put("/api/admin/settings", json=settings, headers=admin_headers).json()["weekend_markup_percent"] == 0


def test_admin_users_and_bonus_adjust(client, admin_headers):
    users = client.get("/api/admin/users?search=Шевченко", headers=admin_headers).json()
    assert len(users) == 1 and users[0]["bookings_count"] > 0 and users[0]["total_spent"] > 0
    before = users[0]["bonus_balance"]
    updated = client.put(f"/api/admin/users/{users[0]['id']}/bonus", json={"amount": 250, "description": "Подарунок"},
                         headers=admin_headers).json()
    assert updated["bonus_balance"] == before + 250
    too_much = client.put(f"/api/admin/users/{users[0]['id']}/bonus", json={"amount": -10**6, "description": "x"},
                          headers=admin_headers)
    assert too_much.status_code == 400
