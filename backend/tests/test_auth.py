from fastapi.testclient import TestClient


def test_register_login_refresh_and_logout_revocation(client: TestClient) -> None:
    register_resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": "priya@example.com",
            "username": "priya_ta",
            "full_name": "Priya Sundaram",
            "password": "StrongPassword123!",
            "spoken_language_code": "ta",
        },
    )
    assert register_resp.status_code == 201
    data = register_resp.json()
    assert data["user"]["email"] == "priya@example.com"
    assert data["user"]["language_preference"]["spoken_language_code"] == "ta"
    access_token = data["tokens"]["access_token"]
    refresh_token = data["tokens"]["refresh_token"]

    me_resp = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    assert me_resp.status_code == 200
    assert me_resp.json()["username"] == "priya_ta"

    refresh_resp = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_token},
    )
    assert refresh_resp.status_code == 200
    new_tokens = refresh_resp.json()
    assert new_tokens["access_token"] != access_token

    # Reusing the old refresh token must fail due to rotation revocation
    reuse_resp = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_token},
    )
    assert reuse_resp.status_code == 401

    # Logout revokes the active access token
    logout_resp = client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": new_tokens["refresh_token"]},
        headers={"Authorization": f"Bearer {new_tokens['access_token']}"},
    )
    assert logout_resp.status_code == 200
    assert logout_resp.json()["revoked"] is True

    revoked_me = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {new_tokens['access_token']}"},
    )
    assert revoked_me.status_code == 401


def test_login_invalid_credentials(client: TestClient) -> None:
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@example.com", "password": "wrong"},
    )
    assert resp.status_code == 401
