from decimal import Decimal

from fitai.main import app
from fitai.schemas import FoodResult


def test_registration_login_and_authenticated_profile(client, credentials):
    registered = client.post("/api/v1/auth/register", json=credentials)
    assert registered.status_code == 201
    assert registered.json()["email"] == credentials["email"]
    assert "password_hash" not in registered.json()
    assert client.post("/api/v1/auth/register", json=credentials).status_code == 409

    login = client.post("/api/v1/auth/login", json=credentials)
    assert login.status_code == 200
    header = {"Authorization": f"Bearer {login.json()['access_token']}"}
    profile = client.patch(
        "/api/v1/users/me/profile",
        headers=header,
        json={"display_name": "Asha", "goal": "healthy_eating", "allergies": ["peanuts"]},
    )
    assert profile.status_code == 200
    assert profile.json()["display_name"] == "Asha"
    assert profile.json()["allergies"] == ["peanuts"]


def test_food_log_uses_provider_record_and_daily_totals(client, auth_header, monkeypatch):
    async def fake_get_food(fdc_id):
        assert fdc_id == 123
        return FoodResult(
            fdc_id=123,
            name="Test food",
            data_type="Foundation",
            calories_per_100g=Decimal("101.2"),
            protein_per_100g=Decimal("4.1"),
            carbohydrates_per_100g=Decimal("20.3"),
            fat_per_100g=Decimal("0.7"),
        )

    monkeypatch.setattr("fitai.main.get_food", fake_get_food)
    created = client.post(
        "/api/v1/meals",
        headers=auth_header,
        json={"meal_type": "lunch", "items": [{"fdc_id": 123, "portion_g": 150}]},
    )
    assert created.status_code == 201
    item = created.json()["items"][0]
    assert item["calories_kcal"] == "151.80"
    assert item["protein_g"] == "6.15"

    summary = client.get("/api/v1/health/summary", headers=auth_header).json()
    assert summary["totals"]["calories_kcal"] == "151.80"
    assert summary["totals"]["carbohydrates_g"] == "30.45"
    assert len(summary["meals"]) == 1


def test_meals_require_authentication_and_are_user_scoped(client, credentials, auth_header, monkeypatch):
    assert client.get("/api/v1/meals").status_code == 401
    async def fake_get_food(fdc_id):
        return FoodResult(
            fdc_id=123,
            name="Private meal",
            data_type="Foundation",
            calories_per_100g=Decimal("100"),
            protein_per_100g=Decimal("5"),
            carbohydrates_per_100g=Decimal("10"),
            fat_per_100g=Decimal("2"),
        )

    monkeypatch.setattr("fitai.main.get_food", fake_get_food)
    owner_meal = client.post(
        "/api/v1/meals",
        headers=auth_header,
        json={"meal_type": "lunch", "items": [{"fdc_id": 123, "portion_g": 100}]},
    )
    assert owner_meal.status_code == 201
    second = {"email": "another@example.com", "password": "another-strong-password"}
    client.post("/api/v1/auth/register", json=second)
    token = client.post("/api/v1/auth/login", json=second).json()["access_token"]
    response = client.get("/api/v1/meals", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert response.json() == []


def test_food_search_reports_missing_external_configuration(client, auth_header, monkeypatch):
    monkeypatch.setattr("fitai.services.food_data.settings.fdc_api_key", None)
    response = client.get("/api/v1/foods?q=rice", headers=auth_header)
    assert response.status_code == 503
    assert "Set FDC_API_KEY" in response.json()["detail"]


def test_firebase_config_exposes_only_public_web_settings(client, monkeypatch):
    from fitai.config import settings

    monkeypatch.setattr(settings, "firebase_project_id", "fitai-test")
    monkeypatch.setattr(settings, "firebase_api_key", "public-web-key")
    monkeypatch.setattr(settings, "firebase_auth_domain", "fitai-test.firebaseapp.com")
    monkeypatch.setattr(settings, "firebase_storage_bucket", "fitai-test.firebasestorage.app")
    monkeypatch.setattr(settings, "firebase_messaging_sender_id", "123")
    monkeypatch.setattr(settings, "firebase_app_id", "1:123:web:test")
    response = client.get("/api/v1/config/firebase")
    assert response.status_code == 200
    assert response.json() == {
        "enabled": True,
        "config": {
            "apiKey": "public-web-key",
            "authDomain": "fitai-test.firebaseapp.com",
            "projectId": "fitai-test",
            "storageBucket": "fitai-test.firebasestorage.app",
            "messagingSenderId": "123",
            "appId": "1:123:web:test",
        },
        "emulatorUrl": None,
    }


def test_firebase_auth_links_verified_account_without_replacing_existing_data(
    client, credentials, monkeypatch
):
    from fastapi import HTTPException
    from fitai.config import settings

    client.post("/api/v1/auth/register", json=credentials)
    legacy_id = client.post("/api/v1/auth/login", json=credentials).json()["access_token"]
    profile_before_link = client.patch(
        "/api/v1/users/me/profile",
        headers={"Authorization": f"Bearer {legacy_id}"},
        json={"display_name": "Asha", "goal": "healthy_eating"},
    )
    assert profile_before_link.status_code == 200
    monkeypatch.setattr(settings, "firebase_project_id", "fitai-test")
    def verify_token(token):
        if token != "firebase-id-token":
            raise HTTPException(status_code=401, detail="Invalid Firebase ID token")
        return {
            "uid": "firebase-user-123",
            "email": credentials["email"],
            "email_verified": True,
        }

    monkeypatch.setattr("fitai.security.verify_firebase_id_token", verify_token)
    linked = client.get("/api/v1/users/me", headers={"Authorization": "Bearer firebase-id-token"})
    assert linked.status_code == 200
    assert linked.json()["email"] == credentials["email"]
    profile_after_link = client.get(
        "/api/v1/users/me/profile",
        headers={"Authorization": "Bearer firebase-id-token"},
    )
    assert profile_after_link.json()["display_name"] == "Asha"

    assert client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {legacy_id}"}).status_code == 401
    assert client.post("/api/v1/auth/login", json=credentials).status_code == 410


def test_firebase_auth_rejects_unverified_email(client, monkeypatch):
    from fitai.config import settings

    monkeypatch.setattr(settings, "firebase_project_id", "fitai-test")
    monkeypatch.setattr(
        "fitai.security.verify_firebase_id_token",
        lambda token: {
            "uid": "firebase-user-456",
            "email": "person@example.com",
            "email_verified": False,
        },
    )
    response = client.get("/api/v1/users/me", headers={"Authorization": "Bearer firebase-id-token"})
    assert response.status_code == 403
    assert "Verify your email" in response.json()["detail"]


def test_firebase_users_cannot_read_each_others_profiles(client, monkeypatch):
    from fitai.config import settings

    identities = {
        "first-token": {
            "uid": "firebase-user-first",
            "email": "first@example.com",
            "email_verified": True,
        },
        "second-token": {
            "uid": "firebase-user-second",
            "email": "second@example.com",
            "email_verified": True,
        },
    }
    monkeypatch.setattr(settings, "firebase_project_id", "fitai-test")
    monkeypatch.setattr(
        "fitai.security.verify_firebase_id_token",
        lambda token: identities[token],
    )
    first = {"Authorization": "Bearer first-token"}
    second = {"Authorization": "Bearer second-token"}
    first_user = client.get("/api/v1/users/me", headers=first).json()
    second_user = client.get("/api/v1/users/me", headers=second).json()
    assert first_user["id"] != second_user["id"]

    saved = client.patch(
        "/api/v1/users/me/profile",
        headers=first,
        json={"display_name": "First user"},
    )
    assert saved.status_code == 200
    other_profile = client.get("/api/v1/users/me/profile", headers=second)
    assert other_profile.status_code == 200
    assert other_profile.json()["display_name"] is None
