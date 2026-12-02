from fastapi.testclient import TestClient

URL = "/api/workspace"


def test_get_returns_usd_defaults(client: TestClient) -> None:
    r = client.get(URL)
    assert r.status_code == 200
    data = r.json()
    assert data["currency"] == "USD"
    assert data["locale"] == "en"
    assert data["user_name"] == "Jane Doe"
    assert data["monthly_threshold"] == 0


def test_get_is_idempotent_singleton(client: TestClient) -> None:
    first = client.get(URL).json()
    second = client.get(URL).json()
    assert first == second


def test_patch_currency_toggles(client: TestClient) -> None:
    r = client.patch(URL, json={"currency": "IDR"})
    assert r.status_code == 200
    assert r.json()["currency"] == "IDR"
    assert client.get(URL).json()["currency"] == "IDR"


def test_patch_fractional_amounts_become_cents(client: TestClient) -> None:
    r = client.patch(URL, json={"monthly_threshold": 12.5, "monthly_surplus": 100})
    assert r.status_code == 200
    body = r.json()
    assert body["monthly_threshold"] == 12.5
    assert body["monthly_surplus"] == 100


def test_patch_dashboard_layout_roundtrip(client: TestClient) -> None:
    layout = {"order": ["kpi", "flow"], "hidden": ["heatmap"]}
    r = client.patch(URL, json={"dashboard_layout": layout})
    assert r.status_code == 200
    assert r.json()["dashboard_layout"] == layout


def test_patch_rejects_bad_currency(client: TestClient) -> None:
    r = client.patch(URL, json={"currency": "EUR"})
    assert r.status_code == 422
    assert r.json()["code"] == "VALIDATION_ERROR"


def test_patch_rejects_blank_name(client: TestClient) -> None:
    assert client.patch(URL, json={"user_name": "   "}).status_code == 422
