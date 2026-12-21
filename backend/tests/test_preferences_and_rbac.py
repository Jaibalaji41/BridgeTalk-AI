from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests.conftest import create_admin_user, create_user_with_token


def test_six_initial_languages_available(client: TestClient) -> None:
    resp = client.get("/api/v1/languages")
    assert resp.status_code == 200
    codes = {lang["code"] for lang in resp.json()}
    assert codes == {"en", "ta", "hi", "te", "ml", "kn"}


def test_profile_setup_and_language_preferences(client: TestClient) -> None:
    auth = create_user_with_token(
        client, "karthik@example.com", "karthik_ml", "Karthik Menon", "ml"
    )
    headers = {"Authorization": f"Bearer {auth['tokens']['access_token']}"}

    profile_resp = client.patch(
        "/api/v1/users/me",
        headers=headers,
        json={
            "bio": "Malayalam and English product designer",
            "status_message": "Available for voice translation",
            "onboarding_completed": True,
        },
    )
    assert profile_resp.status_code == 200
    assert profile_resp.json()["onboarding_completed"] is True

    pref_resp = client.put(
        "/api/v1/users/me/preferences",
        headers=headers,
        json={
            "spoken_language_code": "ml",
            "preferred_caption_language_code": "en",
            "preferred_voice_output_language_code": "hi",
            "voice_gender_preference": "male",
            "auto_play_translated_audio": True,
            "show_original_captions": False,
        },
    )
    assert pref_resp.status_code == 200
    pref = pref_resp.json()
    assert pref["spoken_language_code"] == "ml"
    assert pref["preferred_caption_language_code"] == "en"
    assert pref["preferred_voice_output_language_code"] == "hi"

    invalid_pref = client.put(
        "/api/v1/users/me/preferences",
        headers=headers,
        json={
            "spoken_language_code": "zz",
            "preferred_caption_language_code": "en",
            "preferred_voice_output_language_code": "en",
        },
    )
    assert invalid_pref.status_code == 422


def test_role_and_ownership_validation(
    client: TestClient, db_session: Session
) -> None:
    user_a = create_user_with_token(
        client, "usera@example.com", "user_a", "User Alpha", "en"
    )
    user_b = create_user_with_token(
        client, "userb@example.com", "user_b", "User Beta", "te"
    )

    headers_a = {"Authorization": f"Bearer {user_a['tokens']['access_token']}"}
    headers_b = {"Authorization": f"Bearer {user_b['tokens']['access_token']}"}

    # Regular user cannot access admin-only endpoint
    forbidden_list = client.get("/api/v1/users", headers=headers_a)
    assert forbidden_list.status_code == 403

    # User A cannot update User B's profile
    forbidden_patch = client.patch(
        f"/api/v1/users/{user_b['user']['id']}",
        headers=headers_a,
        json={"bio": "Unauthorized edit"},
    )
    assert forbidden_patch.status_code == 403

    # Admin can access admin-only endpoint
    create_admin_user(db_session)
    admin_login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin-test@bridgetalk.ai", "password": "AdminPass123!"},
    )
    assert admin_login.status_code == 200
    admin_headers = {
        "Authorization": f"Bearer {admin_login.json()['tokens']['access_token']}"
    }

    admin_list = client.get("/api/v1/users", headers=admin_headers)
    assert admin_list.status_code == 200
    assert len(admin_list.json()) >= 3

    # User B can still access their own profile
    own_profile = client.get("/api/v1/users/me", headers=headers_b)
    assert own_profile.status_code == 200
