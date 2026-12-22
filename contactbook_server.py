"""
Contact Book Flask Server
Run:  python contactbook_server.py
Open: http://localhost:5000
"""

import json
import os
import tempfile
from typing import Dict, List

from flask import Flask, current_app, jsonify, request, send_from_directory
from flask_cors import CORS

from config import Config
from contactbook_schemas import FieldError, parse_contact_request


BASE_DIR = Config.BASE_DIR
CONTACTS_FILE = Config.CONTACTS_FILE


def _contacts_path() -> str:
    """Return the configured contacts file, including outside request handlers."""
    try:
        return current_app.config.get("CONTACTS_FILE", CONTACTS_FILE)
    except RuntimeError:
        return CONTACTS_FILE


def _backup_corrupt_file(path: str) -> None:
    """Preserve malformed data before allowing a fresh contact list to be saved."""
    backup_path = f"{path}.corrupt"
    suffix = 1
    while os.path.exists(backup_path):
        backup_path = f"{path}.corrupt.{suffix}"
        suffix += 1
    os.replace(path, backup_path)
    print(f"[server] invalid contact data preserved at {backup_path}")


def _load_contacts() -> List[Dict]:
    contacts_file = _contacts_path()
    try:
        with open(contacts_file, "r", encoding="utf-8") as file:
            data = json.load(file)
    except FileNotFoundError:
        return []
    except (json.JSONDecodeError, UnicodeDecodeError):
        _backup_corrupt_file(contacts_file)
        return []

    if isinstance(data, dict) and isinstance(data.get("contacts"), list):
        data = data["contacts"]
    valid = isinstance(data, list) and all(
        isinstance(contact, dict)
        and all(isinstance(contact.get(key), str) for key in ("name", "phone", "email"))
        for contact in data
    )
    if not valid:
        _backup_corrupt_file(contacts_file)
        return []
    return data


def _save_contacts(contacts: List[Dict]) -> bool:
    """Write to a same-directory temporary file, then atomically replace the store."""
    contacts_file = _contacts_path()
    temp_path = None
    try:
        directory = os.path.dirname(os.path.abspath(contacts_file))
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=directory,
            prefix=f".{os.path.basename(contacts_file)}.", suffix=".tmp",
            delete=False,
        ) as file:
            temp_path = file.name
            json.dump(contacts, file, indent=2, ensure_ascii=False)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temp_path, contacts_file)
        return True
    except (OSError, TypeError, ValueError) as error:
        print(f"[server] contact save failed: {type(error).__name__}")
        if temp_path and os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except OSError:
                pass
        return False


def _index_by_name(contacts: List[Dict], name: str) -> int:
    key = (name or "").strip().lower()
    for index, contact in enumerate(contacts):
        if (contact.get("name") or "").strip().lower() == key:
            return index
    return -1


def _api_error(code: str, message: str, status: int, details=None):
    return jsonify({
        "success": False,
        "code": code,
        "error": message,
        "details": details or [],
    }), status


def _storage_error():
    return _api_error("storage_unavailable", "Contact storage is unavailable", 500)


def _validation_response(issues, code="validation_error"):
    messages = [issue.message for issue in issues]
    if any(message == "is required" or message == "must be a string" for message in messages):
        message = "All fields are required"
    elif any("10 digits" in message for message in messages):
        message = "Phone must contain at least 10 digits"
    elif any("email address" in message for message in messages):
        message = "Invalid email format"
    elif any(issue.field == "$" for issue in issues):
        message = "Invalid JSON object"
        code = "invalid_json"
    else:
        message = "Invalid request fields"

    return _api_error(
        code,
        message,
        400,
        [{"field": issue.field, "message": issue.message} for issue in issues],
    )


def _contact_request():
    # Require a JSON content type: a cross-site <form> or "simple" fetch can
    # only send text/plain or form bodies, so this blocks CSRF-style writes.
    if not request.is_json:
        return None, _validation_response(
            [FieldError(field="$", message="must be sent as application/json")],
            code="invalid_json",
        )
    try:
        body = request.get_json()
    except Exception:
        return None, _validation_response(
            [FieldError(field="$", message="must be valid JSON")],
            code="invalid_json",
        )

    payload, issues = parse_contact_request(body)
    if issues:
        return None, _validation_response(issues)
    return payload, None

def create_app(config=None) -> Flask:
    """Create and configure the contact book web application."""
    app = Flask(__name__)
    app.config.from_object(Config)
    if config is not None:
        if isinstance(config, dict):
            app.config.update(config)
        else:
            app.config.from_object(config)
    # Only the listed origins may call the API from another site; the bundled
    # web UI is same-origin and does not need CORS at all.
    CORS(app, resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}})

    @app.route("/")
    def home():
        # index.html lives in the project root (not templates/) and contains
        # no Jinja markup, so serve it as a static file.
        return send_from_directory(app.config["BASE_DIR"], "index.html")

    @app.route("/script.js")
    def js():
        return send_from_directory(app.config["BASE_DIR"], "script.js")

    @app.route("/style.css")
    def css():
        return send_from_directory(app.config["BASE_DIR"], "style.css")

    @app.route("/api/contacts", methods=["GET"])
    def api_list():
        try:
            contacts = _load_contacts()
        except OSError:
            return _storage_error()
        return jsonify({"success": True, "data": contacts, "count": len(contacts)})

    @app.route("/api/contacts", methods=["POST"])
    def api_add():
        payload, error_response = _contact_request()
        if error_response:
            return error_response
        name, phone, email = payload.name, payload.phone, payload.email

        try:
            contacts = _load_contacts()
        except OSError:
            return _storage_error()
        if _index_by_name(contacts, name) != -1:
            return _api_error("duplicate_contact", "Contact with that name already exists", 400)
        contacts.append({"name": name, "phone": phone, "email": email})
        if not _save_contacts(contacts):
            return _storage_error()
        return jsonify({"success": True, "message": "Contact added"})

    @app.route("/api/contacts/<name>", methods=["PUT"])
    def api_update(name):
        payload, error_response = _contact_request()
        if error_response:
            return error_response
        new_name, phone, email = payload.name, payload.phone, payload.email

        try:
            contacts = _load_contacts()
        except OSError:
            return _storage_error()
        index = _index_by_name(contacts, name)
        if index == -1:
            return _api_error("not_found", "Contact not found", 404)
        other = _index_by_name(contacts, new_name)
        if other != -1 and other != index:
            return _api_error("duplicate_contact", "Another contact already has that name", 400)
        contacts[index] = {"name": new_name, "phone": phone, "email": email}
        if not _save_contacts(contacts):
            return _storage_error()
        return jsonify({"success": True, "message": "Contact updated"})

    @app.route("/api/contacts/<name>", methods=["DELETE"])
    def api_delete(name):
        try:
            contacts = _load_contacts()
        except OSError:
            return _storage_error()
        index = _index_by_name(contacts, name)
        if index == -1:
            return _api_error("not_found", "Contact not found", 404)
        contacts.pop(index)
        if not _save_contacts(contacts):
            return _storage_error()
        return jsonify({"success": True, "message": f"Deleted '{name}'"})

    return app


app = create_app()


if __name__ == "__main__":
    print("=" * 64)
    print("Contact Book Server")
    print(f"Serving from: {app.config['BASE_DIR']}")
    print(f"Contacts file: {app.config['CONTACTS_FILE']}")
    print(f"Exists: {os.path.exists(app.config['CONTACTS_FILE'])}")
    print("=" * 64)
    app.run(host=app.config["HOST"], port=app.config["PORT"], debug=app.config["DEBUG"])
