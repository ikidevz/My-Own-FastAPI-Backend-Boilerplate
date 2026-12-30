from conftest import CREDS


def verify(client, outbox):
    assert client.post("/api/v1/auth/verify", json={"token": outbox[-1]}).status_code == 204

def test_auth_flow(client, outbox):
    assert client.post("/api/v1/auth/register", json=CREDS).status_code == 201
    assert client.post("/api/v1/auth/login", json=CREDS).status_code == 403
    verify(client, outbox)
    old = client.post("/api/v1/auth/login", json=CREDS).json()
    auth = {"Authorization": f"Bearer {old['access_token']}"}
    assert client.get("/api/v1/users/me", headers=auth).status_code == 200
    assert client.get("/api/v1/users", headers={**auth, "X-Tenant-Id": "acme"}).status_code == 403
    body = {"refresh_token": old["refresh_token"]}
    new = client.post("/api/v1/auth/refresh", json=body).json()
    assert client.post("/api/v1/auth/refresh", json=body).status_code == 401  # reuse
    again = {"refresh_token": new["refresh_token"]}
    assert client.post("/api/v1/auth/refresh", json=again).status_code == 401  # all revoked

def test_rejects_bad_input(client):
    r = client.post("/api/v1/auth/register", json={**CREDS, "role": "admin"})
    assert r.status_code == 422
    assert CREDS["password"] not in r.text
    assert client.get("/api/v1/users/me").status_code == 401
    assert client.get("/ready").status_code == 200
