"""API + end-to-end pipeline tests."""

from tests.conftest import auth_headers


def test_login_returns_jwt(client):
    res = client.post(
        "/auth/login", json={"email": "scientist@ytrace.in", "password": "scientist123"}
    )
    assert res.status_code == 200
    assert res.json()["access_token"]
    assert res.json()["role"] == "scientist"


def test_login_rejects_bad_password(client):
    res = client.post("/auth/login", json={"email": "scientist@ytrace.in", "password": "wrong"})
    assert res.status_code == 401


def test_role_guard_blocks_field_officer_from_reports(client):
    headers = auth_headers(client, "field@ytrace.in", "field123")
    res = client.post(
        "/reports/generate", json={"case_id": 1, "analysis_run_id": 1}, headers=headers
    )
    assert res.status_code == 403


def test_full_pipeline_case_to_report(client):
    headers = auth_headers(client, "scientist@ytrace.in", "scientist123")

    case = client.post("/cases", json={"title": "E2E Test Case"}, headers=headers)
    assert case.status_code == 200
    case_id = case.json()["id"]

    run = client.post(
        "/analysis/run", data={"case_id": case_id, "demo": "mixture"}, headers=headers
    )
    assert run.status_code == 200, run.text
    body = run.json()
    assert body["status"] == "complete"
    assert body["lr_value"] is not None
    assert body["noc_posterior"]["noc"] >= 1

    report = client.post(
        "/reports/generate",
        json={"case_id": case_id, "analysis_run_id": body["id"]},
        headers=headers,
    )
    assert report.status_code == 200, report.text
    assert report.json()["status"] == "ready"


def test_custody_verifies_for_seeded_case(client):
    headers = auth_headers(client, "supervisor@ytrace.in", "supervisor123")
    res = client.get("/custody/1/verify", headers=headers)
    assert res.status_code == 200
    assert res.json()["valid"] is True
