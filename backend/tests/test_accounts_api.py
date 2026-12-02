from typing import Any

from fastapi.testclient import TestClient

from tests.conftest import CategoryIds

URL = "/api/accounts"


def payload(**over: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "name": "Chase Checking",
        "institution": "Chase",
        "account_type": "checking",
        "mask_last4": "4921",
        "balance": 2500.50,
        "apy_bps": 0,
    }
    body.update(over)
    return body


def create(client: TestClient, **over: Any) -> dict[str, Any]:
    r = client.post(URL, json=payload(**over))
    assert r.status_code == 201, r.text
    return r.json()


def test_create_and_list(client: TestClient) -> None:
    data = create(client)
    assert data["name"] == "Chase Checking"
    assert data["balance"] == 2500.5
    assert data["is_active"] is True

    listed = client.get(URL).json()
    assert [a["name"] for a in listed] == ["Chase Checking"]


def test_balance_stored_as_cents(client: TestClient) -> None:
    data = create(client, balance="19.99")
    assert data["balance"] == 19.99


def test_duplicate_name_conflicts(client: TestClient) -> None:
    create(client)
    r = client.post(URL, json=payload())
    assert r.status_code == 409
    assert r.json()["code"] == "ACCOUNT_EXISTS"


def test_bad_account_type_rejected(client: TestClient) -> None:
    r = client.post(URL, json=payload(account_type="crypto"))
    assert r.status_code == 422


def test_get_and_404(client: TestClient) -> None:
    data = create(client)
    assert client.get(f"{URL}/{data['id']}").json()["id"] == data["id"]
    r = client.get(f"{URL}/9999")
    assert r.status_code == 404
    assert r.json()["code"] == "ACCOUNT_NOT_FOUND"


def test_patch_updates_fields(client: TestClient) -> None:
    data = create(client)
    r = client.patch(
        f"{URL}/{data['id']}", json={"name": "Main Checking", "apy_bps": 25}
    )
    assert r.status_code == 200
    assert r.json()["name"] == "Main Checking"
    assert r.json()["apy_bps"] == 25


def test_delete(client: TestClient) -> None:
    data = create(client)
    assert client.delete(f"{URL}/{data['id']}").status_code == 204
    assert client.get(f"{URL}/{data['id']}").status_code == 404


def test_delete_in_use_conflicts(client: TestClient, cat: CategoryIds) -> None:
    account = create(client)
    client.post(
        "/api/transactions",
        json={
            "amount": 10,
            "type": "expense",
            "date": "2026-10-01",
            "description": "Lunch",
            "category_id": cat["expense", "Groceries"],
            "account_id": account["id"],
        },
    )
    r = client.delete(f"{URL}/{account['id']}")
    assert r.status_code == 409
    assert r.json()["code"] == "ACCOUNT_IN_USE"
