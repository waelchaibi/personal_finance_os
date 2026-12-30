from tests.import_helpers import SIGNED_MAPPING, upload_fixture


def test_reimport_of_same_file_adds_no_transactions(client) -> None:
    first = upload_fixture(client, "known_signed.csv")
    batch_id = first.json()["id"]
    client.post(f"/imports/{batch_id}/mapping", json=SIGNED_MAPPING)
    committed = client.post(f"/imports/{batch_id}/commit")
    assert committed.status_code == 200
    after_first = client.get("/transactions").json()

    second = upload_fixture(client, "known_signed.csv")
    assert second.status_code == 200
    assert second.json()["reused"] is True
    assert second.json()["id"] == batch_id
    again = client.post(f"/imports/{batch_id}/commit")
    assert again.status_code == 200
    after_second = client.get("/transactions").json()
    assert len(after_second) == len(after_first)


def test_similar_row_is_flagged_and_not_auto_merged(client) -> None:
    first = upload_fixture(client, "known_signed.csv")
    batch_id = first.json()["id"]
    client.post(f"/imports/{batch_id}/mapping", json=SIGNED_MAPPING)
    client.post(f"/imports/{batch_id}/commit")
    before = len(client.get("/transactions").json())

    similar = upload_fixture(client, "similar_row.csv")
    similar_id = similar.json()["id"]
    mapped = client.post(f"/imports/{similar_id}/mapping", json=SIGNED_MAPPING)
    assert mapped.status_code == 200
    row = mapped.json()["rows"][0]
    assert row["duplicate_status"] == "similar"
    assert row["review_status"] == "pending"
    blocked = client.post(f"/imports/{similar_id}/commit")
    assert blocked.status_code == 400
    assert len(client.get("/transactions").json()) == before
