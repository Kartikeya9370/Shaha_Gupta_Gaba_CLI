import json

import pytest

import contact_book
import contactbook_server
from contactbook_server import create_app


@pytest.fixture
def contact_api(tmp_path):
    contacts_file = tmp_path / "contacts.json"
    app = create_app({"TESTING": True, "CONTACTS_FILE": str(contacts_file)})
    return app.test_client(), contacts_file


def add_contact(client, name, phone, email):
    return client.post("/api/contacts", json={"name": name, "phone": phone, "email": email})


def read_contacts(contacts_file):
    return json.loads(contacts_file.read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    ("payload", "expected_error"),
    [
        ({"name": "", "phone": "1234567890", "email": "alice@example.com"}, "All fields are required"),
        ({"name": "Alice", "phone": "12345", "email": "alice@example.com"}, "Phone must contain at least 10 digits"),
        ({"name": "Alice", "phone": "1234567890", "email": "not-an-email"}, "Invalid email format"),
        ({"name": 123, "phone": "1234567890", "email": "alice@example.com"}, "All fields are required"),
    ],
)
def test_add_rejects_invalid_contact_fields(contact_api, payload, expected_error):
    client, contacts_file = contact_api
    response = client.post("/api/contacts", json=payload)
    assert response.status_code == 400
    body = response.get_json()
    assert body["error"] == expected_error
    assert body["code"] == "validation_error"
    assert body["details"]
    assert not contacts_file.exists()


def test_add_rejects_duplicate_name_without_changing_saved_data(contact_api):
    client, contacts_file = contact_api
    original = {"name": "Alice", "phone": "1234567890", "email": "alice@example.com"}
    assert add_contact(client, **original).status_code == 200
    duplicate = add_contact(client, "alice", "0987654321", "another@example.com")
    assert duplicate.status_code == 400
    assert "already exists" in duplicate.get_json()["error"]
    assert duplicate.get_json()["code"] == "duplicate_contact"
    assert duplicate.get_json()["details"] == []
    assert read_contacts(contacts_file) == [original]


def test_update_changes_and_persists_contact(contact_api):
    client, contacts_file = contact_api
    original = {"name": "Alice", "phone": "1234567890", "email": "alice@example.com"}
    updated = {"name": "Alice Smith", "phone": "+33 6 12 34 56 78", "email": "alice.smith@example.com"}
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


def test_invalid_json_request_returns_bad_request(contact_api):
    client, _ = contact_api
    response = client.post("/api/contacts", data="{", content_type="application/json")
    assert response.status_code == 400
    assert response.get_json() == {
        "success": False,
        "code": "invalid_json",
        "error": "Invalid JSON object",
        "details": [{"field": "$", "message": "must be valid JSON"}],
    }


@pytest.mark.parametrize("payload", [[1], "not an object", None])
def test_non_object_json_body_returns_bad_request(contact_api, payload):
    client, _ = contact_api
    response = client.post("/api/contacts", json=payload)
    assert response.status_code == 400
    assert response.get_json()["error"] == "Invalid JSON object"
    assert response.get_json()["code"] == "invalid_json"
    assert response.get_json()["details"][0]["field"] == "$"


def test_corrupt_json_is_preserved_and_api_can_recover(contact_api):
    client, contacts_file = contact_api
    corrupt = b'{"unfinished":'
    contacts_file.write_bytes(corrupt)
    response = client.get("/api/contacts")
    assert response.status_code == 200
    assert response.get_json()["data"] == []
    backup = contacts_file.with_name("contacts.json.corrupt")
    assert backup.read_bytes() == corrupt

    added = add_contact(client, "Alice", "1234567890", "alice@example.com")
    assert added.status_code == 200
    assert read_contacts(contacts_file) == [
        {"name": "Alice", "phone": "1234567890", "email": "alice@example.com"}
    ]
    assert backup.read_bytes() == corrupt


def test_api_save_failure_returns_error_and_keeps_original_file(contact_api, monkeypatch):
    client, contacts_file = contact_api
    original = b"[]"
    contacts_file.write_bytes(original)

    def fail_replace(source, target):
        raise OSError("simulated interrupted write")

    monkeypatch.setattr(contactbook_server.os, "replace", fail_replace)
    response = add_contact(client, "Alice", "1234567890", "alice@example.com")
    assert response.status_code == 500
    assert response.get_json() == {
        "success": False,
        "code": "storage_unavailable",
        "error": "Contact storage is unavailable",
        "details": [],
    }
    assert contacts_file.read_bytes() == original


def test_cli_save_failure_keeps_original_file_and_memory(tmp_path, monkeypatch):
    contacts_file = tmp_path / "cli-contacts.json"
    original = [{"name": "Bob", "phone": "0987654321", "email": "bob@example.com"}]
    contacts_file.write_text(json.dumps(original), encoding="utf-8")
    book = contact_book.ContactBook(str(contacts_file))

    def fail_replace(source, target):
        raise OSError("simulated interrupted write")

    monkeypatch.setattr(contact_book.os, "replace", fail_replace)
    assert not book.add_contact("Alice", "1234567890", "alice@example.com")
    assert json.loads(contacts_file.read_text(encoding="utf-8")) == original
    assert book.contacts == original

def test_invalid_contact_returns_field_level_schema_errors(contact_api):
    client, _ = contact_api
    response = client.post(
        "/api/contacts",
        json={"name": "Ada", "phone": 123, "email": "not-an-email"},
    )
    assert response.status_code == 400
    body = response.get_json()
    assert body["code"] == "validation_error"
    assert {issue["field"] for issue in body["details"]} == {"phone"}
    assert body["details"][0]["message"] == "must be a string"


def test_unknown_request_fields_are_rejected(contact_api):
    client, _ = contact_api
    response = client.post(
        "/api/contacts",
        json={
            "name": "Ada",
            "phone": "1234567890",
            "email": "ada@example.com",
            "admin": True,
        },
    )
    assert response.status_code == 400
    body = response.get_json()
    assert body["code"] == "validation_error"
    assert body["details"] == [{"field": "admin", "message": "is not allowed"}]


@pytest.mark.parametrize(
    ("payload", "expected_error", "expected_field"),
    [
        ({"name": "", "phone": "1234567890", "email": "alice@example.com"}, "All fields are required", "name"),
        ({"name": "Alice", "phone": "12345", "email": "alice@example.com"}, "Phone must contain at least 10 digits", "phone"),
        ({"name": "Alice", "phone": "1234567890", "email": "not-an-email"}, "Invalid email format", "email"),
    ],
)
def test_update_rejects_invalid_fields_with_structured_errors(
    contact_api, payload, expected_error, expected_field
):
    client, contacts_file = contact_api
    original = {"name": "Alice", "phone": "1234567890", "email": "alice@example.com"}
    assert add_contact(client, **original).status_code == 200
    response = client.put("/api/contacts/Alice", json=payload)
    assert response.status_code == 400
    body = response.get_json()
    assert body["success"] is False
    assert body["code"] == "validation_error"
    assert body["error"] == expected_error
    assert [issue["field"] for issue in body["details"]] == [expected_field]
    assert read_contacts(contacts_file) == [original]


def test_update_rejects_unknown_fields(contact_api):
    client, _ = contact_api
    assert add_contact(client, "Alice", "1234567890", "alice@example.com").status_code == 200
    response = client.put(
        "/api/contacts/Alice",
        json={"name": "Alice", "phone": "1234567890", "email": "alice@example.com", "admin": True},
    )
    assert response.status_code == 400
    assert response.get_json()["details"] == [{"field": "admin", "message": "is not allowed"}]


def test_update_missing_contact_returns_structured_not_found(contact_api):
    client, _ = contact_api
    response = client.put(
        "/api/contacts/Nobody",
        json={"name": "Nobody", "phone": "1234567890", "email": "nobody@example.com"},
    )
    assert response.status_code == 404
    assert response.get_json() == {
        "success": False,
        "code": "not_found",
        "error": "Contact not found",
        "details": [],
    }


def test_delete_missing_contact_returns_structured_not_found(contact_api):
    client, _ = contact_api
    response = client.delete("/api/contacts/Nobody")
    assert response.status_code == 404
    assert response.get_json() == {
        "success": False,
        "code": "not_found",
        "error": "Contact not found",
        "details": [],
    }


@pytest.mark.parametrize(
    ("path", "content_type"),
    [("/", "text/html"), ("/script.js", "javascript"), ("/style.css", "text/css")],
)
def test_web_ui_assets_are_served(contact_api, path, content_type):
    client, _ = contact_api
    response = client.get(path)
    assert response.status_code == 200
    assert content_type in response.content_type
    response.close()


def test_post_without_json_content_type_is_rejected(contact_api):
    client, contacts_file = contact_api
    response = client.post(
        "/api/contacts",
        data=json.dumps({"name": "Mallory", "phone": "1234567890", "email": "m@example.com"}),
        content_type="text/plain",
    )
    assert response.status_code == 400
    body = response.get_json()
    assert body["code"] == "invalid_json"
    assert body["details"] == [{"field": "$", "message": "must be sent as application/json"}]
    assert not contacts_file.exists()


def test_cors_allows_configured_origin_only(contact_api):
    client, _ = contact_api
    allowed = client.get("/api/contacts", headers={"Origin": "http://localhost:5000"})
    assert allowed.headers.get("Access-Control-Allow-Origin") == "http://localhost:5000"

    other = client.get("/api/contacts", headers={"Origin": "https://evil.example"})
    assert "Access-Control-Allow-Origin" not in other.headers

    preflight = client.options(
        "/api/contacts/Alice",
        headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "DELETE"},
    )
    assert "Access-Control-Allow-Origin" not in preflight.headers


def test_cors_origins_can_be_configured(tmp_path):
    app = create_app({
        "TESTING": True,
        "CONTACTS_FILE": str(tmp_path / "contacts.json"),
        "CORS_ORIGINS": ["http://localhost:3000"],
    })
    response = app.test_client().get("/api/contacts", headers={"Origin": "http://localhost:3000"})
    assert response.headers.get("Access-Control-Allow-Origin") == "http://localhost:3000"
