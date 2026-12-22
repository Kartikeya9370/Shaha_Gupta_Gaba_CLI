import json

import pytest

import contact_book

ALICE = {"name": "Alice", "phone": "1234567890", "email": "alice@example.com"}
BOB = {"name": "Bob", "phone": "0987654321", "email": "bob@example.com"}
CAROL = {"name": "Carol", "phone": "5550100123", "email": "carol@example.com"}


@pytest.fixture
def contacts_file(tmp_path):
    path = tmp_path / "contacts.json"
    path.write_text(json.dumps([ALICE]), encoding="utf-8")
    return path


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_externally(path, contacts):
    """Simulate the Flask server changing the shared file while the CLI is open."""
    path.write_text(json.dumps(contacts), encoding="utf-8")


def answer(monkeypatch, *values):
    replies = iter(values)
    monkeypatch.setattr("builtins.input", lambda prompt="": next(replies))


@pytest.mark.parametrize(
    ("name", "phone", "email"),
    [
        ("Alice2", "1234567890", "a@example.com"),
        ("", "1234567890", "a@example.com"),
        ("Dave", "12345", "dave@example.com"),
        ("Dave", "1234567890", "not-an-email"),
    ],
)
def test_contact_validation_rejects_bad_fields(name, phone, email):
    with pytest.raises(ValueError):
        contact_book.Contact(name, phone, email)


def test_add_rejects_case_insensitive_duplicate(contacts_file):
    book = contact_book.ContactBook(str(contacts_file))
    assert not book.add_contact("alice", "1112223333", "other@example.com")
    assert read(contacts_file) == [ALICE]


def test_add_keeps_contacts_written_by_another_process(contacts_file):
    book = contact_book.ContactBook(str(contacts_file))
    write_externally(contacts_file, [ALICE, BOB])
    assert book.add_contact(CAROL["name"], CAROL["phone"], CAROL["email"])
    assert read(contacts_file) == [ALICE, BOB, CAROL]


def test_delete_keeps_contacts_written_by_another_process(contacts_file, monkeypatch):
    book = contact_book.ContactBook(str(contacts_file))
    write_externally(contacts_file, [ALICE, BOB])
    answer(monkeypatch, "yes")
    assert book.delete_contact("alice")
    assert read(contacts_file) == [BOB]


def test_update_keeps_contacts_written_by_another_process(contacts_file, monkeypatch):
    book = contact_book.ContactBook(str(contacts_file))
    write_externally(contacts_file, [ALICE, BOB])
    answer(monkeypatch, "", "+33 6 12 34 56 78", "")
    assert book.update_contact("Alice")
    assert read(contacts_file) == [{**ALICE, "phone": "+33 6 12 34 56 78"}, BOB]


def test_update_rejects_renaming_to_existing_contact(contacts_file, monkeypatch):
    write_externally(contacts_file, [ALICE, BOB])
    book = contact_book.ContactBook(str(contacts_file))
    answer(monkeypatch, "bob", "", "")
    assert not book.update_contact("Alice")
    assert read(contacts_file) == [ALICE, BOB]


def test_exit_does_not_overwrite_changes_made_elsewhere(contacts_file, monkeypatch):
    book = contact_book.ContactBook(str(contacts_file))
    write_externally(contacts_file, [ALICE, BOB])
    answer(monkeypatch, "0")
    book.run()
    assert read(contacts_file) == [ALICE, BOB]


def test_search_matches_name_phone_and_email(contacts_file, capsys):
    write_externally(contacts_file, [ALICE, BOB])
    book = contact_book.ContactBook(str(contacts_file))
    assert book.search_contact("BOB@EXAMPLE") == [BOB]
    assert book.search_contact("12345") == [ALICE]
    assert book.search_contact("nobody") == []


def test_corrupt_file_is_preserved(tmp_path):
    path = tmp_path / "contacts.json"
    path.write_bytes(b"[not json")
    book = contact_book.ContactBook(str(path))
    assert book.contacts == []
    assert (tmp_path / "contacts.json.corrupt").read_bytes() == b"[not json"
