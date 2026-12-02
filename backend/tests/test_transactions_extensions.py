from typing import Any

from fastapi.testclient import TestClient

from tests.conftest import CategoryIds
from tests.test_transactions_api import create, payload

URL = "/api/transactions"


def _create_account(client: TestClient, name: str) -> int:
    r = client.post(
        "/api/accounts",
        json={"name": name, "account_type": "checking", "balance": 1000},
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


# ---------- extended fields ----------
def test_create_persists_settlement_fields(
    client: TestClient, cat: CategoryIds
) -> None:
    account_id = _create_account(client, "Chase Checking")
    data = create(
        client,
        cat,
        account_id=account_id,
        settlement_status="PENDING",
        note="split with Sam",
        fee=1.25,
        txn_time="13:45:00",
    )
    assert data["account_id"] == account_id
    assert data["account_name"] == "Chase Checking"
    assert data["settlement_status"] == "PENDING"
    assert data["note"] == "split with Sam"
    assert data["fee"] == 1.25
    assert data["txn_time"] == "13:45:00"


def test_defaults_when_omitted(client: TestClient, cat: CategoryIds) -> None:
    data = create(client, cat)
    assert data["settlement_status"] == "CLEARED"
    assert data["fee"] == 0
    assert data["account_id"] is None
    assert data["account_name"] is None
    assert data["note"] is None


def test_unknown_account_rejected(client: TestClient, cat: CategoryIds) -> None:
    r = client.post(URL, json=payload(cat, account_id=9999))
    assert r.status_code == 422
    assert r.json()["code"] == "ACCOUNT_NOT_FOUND"


# ---------- filters & sort ----------
def test_filter_by_account_and_settlement(client: TestClient, cat: CategoryIds) -> None:
    a1 = _create_account(client, "Account One")
    a2 = _create_account(client, "Account Two")
    create(client, cat, description="one", account_id=a1)
    create(client, cat, description="two", account_id=a2)
    create(
        client, cat, description="pending", account_id=a1, settlement_status="PENDING"
    )

    assert client.get(URL, params={"account_ids": [a1]}).json()["total"] == 2
    assert client.get(URL, params={"account_ids": [a1, a2]}).json()["total"] == 3
    assert client.get(URL, params={"status": "PENDING"}).json()["total"] == 1
    assert client.get(URL, params={"status": "CLEARED"}).json()["total"] == 2


def test_sort_by_amount(client: TestClient, cat: CategoryIds) -> None:
    create(client, cat, description="small", amount=5)
    create(client, cat, description="big", amount=500)
    asc = client.get(URL, params={"sort_by": "amount", "sort_dir": "asc"}).json()
    assert [i["description"] for i in asc["items"]] == ["small", "big"]
    desc = client.get(URL, params={"sort_by": "amount", "sort_dir": "desc"}).json()
    assert [i["description"] for i in desc["items"]] == ["big", "small"]


def test_needs_category_shortcut(
    client: TestClient, cat: CategoryIds, active_model: Any
) -> None:
    body = payload(cat)
    del body["category_id"]
    assert client.post(URL, json=body).status_code == 201
    assert client.get(URL, params={"needs_category": True}).json()["total"] == 1
    assert client.get(URL, params={"status": "PREDICTED"}).json()["total"] == 1


# ---------- inline category PATCH ----------
def test_patch_category_updates_and_confirms(
    client: TestClient, cat: CategoryIds
) -> None:
    data = create(client, cat)
    new_cat = cat["expense", "Shopping"]
    r = client.patch(f"{URL}/{data['id']}/category", json={"category_id": new_cat})
    assert r.status_code == 200
    assert r.json()["category_name"] == "Shopping"
    assert client.get(f"{URL}/{data['id']}").json()["category_id"] == new_cat


def test_patch_category_type_mismatch(client: TestClient, cat: CategoryIds) -> None:
    data = create(client, cat)
    r = client.patch(
        f"{URL}/{data['id']}/category", json={"category_id": cat["income", "Salary"]}
    )
    assert r.status_code == 422
    assert r.json()["code"] == "CATEGORY_TYPE_MISMATCH"


# ---------- bulk ----------
def test_bulk_categorize(client: TestClient, cat: CategoryIds) -> None:
    ids = [create(client, cat)["id"] for _ in range(3)]
    r = client.post(
        URL + "/bulk",
        json={
            "action": "categorize",
            "ids": ids,
            "category_id": cat["expense", "Shopping"],
        },
    )
    assert r.status_code == 200
    assert r.json()["updated"] == 3
    assert client.get(f"{URL}/{ids[0]}").json()["category_name"] == "Shopping"


def test_bulk_delete(client: TestClient, cat: CategoryIds) -> None:
    ids = [create(client, cat)["id"] for _ in range(2)]
    r = client.post(URL + "/bulk", json={"action": "delete", "ids": ids})
    assert r.status_code == 200
    assert r.json()["updated"] == 2
    assert client.get(URL).json()["total"] == 0


def test_bulk_confirm(client: TestClient, cat: CategoryIds, active_model: Any) -> None:
    body = payload(cat)
    del body["category_id"]
    txn_id = client.post(URL, json=body).json()["id"]
    detail = client.get(f"{URL}/{txn_id}").json()
    assert detail["classification"]["status"] == "PREDICTED"
    r = client.post(URL + "/bulk", json={"action": "confirm", "ids": [txn_id]})
    assert r.json()["updated"] == 1
    detail = client.get(f"{URL}/{txn_id}").json()
    assert detail["classification"]["status"] == "CONFIRMED"


def test_bulk_categorize_requires_category(
    client: TestClient, cat: CategoryIds
) -> None:
    txn_id = create(client, cat)["id"]
    r = client.post(URL + "/bulk", json={"action": "categorize", "ids": [txn_id]})
    assert r.status_code == 422
    assert r.json()["code"] == "CATEGORY_REQUIRED"


# ---------- CSV export ----------
def test_export_csv_respects_filters(client: TestClient, cat: CategoryIds) -> None:
    create(client, cat, description="Indomaret run", amount=12.5)
    create(
        client,
        cat,
        description="Other",
        type="income",
        amount=100,
        category_id=cat["income", "Salary"],
    )
    r = client.get(URL + "/export", params={"type": "expense"})
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/csv")
    assert "attachment" in r.headers["content-disposition"]
    lines = [ln for ln in r.text.splitlines() if ln]
    assert lines[0].split(",")[0] == "id"
    assert len(lines) == 2  # header + one expense row
    assert "Indomaret run" in r.text
