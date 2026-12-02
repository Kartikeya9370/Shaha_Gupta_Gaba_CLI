import json

import pytest

from contactbook_server import create_app


@pytest.fixture
def contact_api(tmp_path):
    contacts_file = tmp_path / "contacts.json"
    app = create_app(
        {
            "TESTING": True,
            "CONTACTS_FILE": str(contacts_file),
        }
    )
    return app.test_client(), contacts_file


def add_contact(client, name, phone, email):
    return client.post(
        "/api/contacts",
        json={"name": name, "phone": phone, "email": email},
    )


def read_contacts(contacts_file):
    return json.loads(contacts_file.read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    ("payload", "expected_error"),
    [
        (
            {"name": "", "phone": "1234567890", "email": "alice@example.com"},
            "All fields are required",
        ),
        (
            {"name": "Alice", "phone": "12345", "email": "alice@example.com"},
            "Phone must contain at least 10 digits",
        ),
        (
            {"name": "Alice", "phone": "1234567890", "email": "not-an-email"},
            "Invalid email format",
        ),
    ],
)
def test_add_rejects_invalid_contact_fields(contact_api, payload, expected_error):
    client, contacts_file = contact_api

    response = client.post("/api/contacts", json=payload)

    assert response.status_code == 400
    assert response.get_json()["error"] == expected_error
    assert not contacts_file.exists()


def test_add_rejects_duplicate_name_without_changing_saved_data(contact_api):
    client, contacts_file = contact_api
    original = {"name": "Alice", "phone": "1234567890", "email": "alice@example.com"}

    assert add_contact(client, **original).status_code == 200
    duplicate = add_contact(
        client, "alice", "0987654321", "another@example.com"
    )

    assert duplicate.status_code == 400
    assert "already exists" in duplicate.get_json()["error"]
    assert read_contacts(contacts_file) == [original]


def test_update_changes_and_persists_contact(contact_api):
    client, contacts_file = contact_api
    original = {"name": "Alice", "phone": "1234567890", "email": "alice@example.com"}
    updated = {
        "name": "Alice Smith",
        "phone": "+33 6 12 34 56 78",
        "email": "alice.smith@example.com",
    }
    assert add_contact(client, **original).status_code == 200

    response = client.put("/api/contacts/Alice", json=updated)

    assert response.status_code == 200
    assert read_contacts(contacts_file) == [updated]
    assert client.get("/api/contacts").get_json()["data"] == [updated]


def test_update_rejects_renaming_to_another_contact(contact_api):
    client, contacts_file = contact_api
    alice = {"name": "Alice", "phone": "1234567890", "email": "alice@example.com"}
    bob = {"name": "Bob", "phone": "0987654321", "email": "bob@example.com"}
    assert add_contact(client, **alice).status_code == 200
    assert add_contact(client, **bob).status_code == 200

    response = client.put(
        "/api/contacts/Alice",
        json={"name": "bob", "phone": "1234567890", "email": "alice@example.com"},
    )

    assert response.status_code == 400
    assert read_contacts(contacts_file) == [alice, bob]


def test_delete_removes_only_the_named_contact(contact_api):
    client, contacts_file = contact_api
    alice = {"name": "Alice", "phone": "1234567890", "email": "alice@example.com"}
    bob = {"name": "Bob", "phone": "0987654321", "email": "bob@example.com"}
    assert add_contact(client, **alice).status_code == 200
    assert add_contact(client, **bob).status_code == 200

    response = client.delete("/api/contacts/aLiCe")

    assert response.status_code == 200
    assert read_contacts(contacts_file) == [bob]
    assert client.get("/api/contacts").get_json()["data"] == [bob]


def test_delete_missing_contact_returns_not_found_without_changing_data(contact_api):
    client, contacts_file = contact_api
    bob = {"name": "Bob", "phone": "0987654321", "email": "bob@example.com"}
    assert add_contact(client, **bob).status_code == 200

    response = client.delete("/api/contacts/Alice")

    assert response.status_code == 404
    assert read_contacts(contacts_file) == [bob]
