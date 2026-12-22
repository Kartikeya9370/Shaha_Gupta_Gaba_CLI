# Contact Book – Terminal & Web Application

[![CI](https://github.com/Kartikeya9370/Shaha_Gupta_Gaba_CLI/actions/workflows/ci.yml/badge.svg)](https://github.com/Kartikeya9370/Shaha_Gupta_Gaba_CLI/actions/workflows/ci.yml)

A contact book you can use from the **terminal** or the **browser**. A Python CLI and a Flask REST API (with a JavaScript web UI) share the same `contacts.json` file, so a contact added in one interface shows up in the other.

Group project by **Shaha**, **Gupta** and **Gaba**.

- [Features](#features)
- [Architecture](#architecture)
- [Quick start](#quick-start)
- [API summary](#api-summary)
- [Testing](#testing)
- [Project structure](#project-structure)
- [Code walkthrough](#code-walkthrough)

## Features

- **Terminal app** (`contact_book.py`): list, add, search, edit and delete contacts from a text menu; standard library only.
- **REST API** (`contactbook_server.py`): JSON endpoints for the same operations, built with a Flask application factory.
- **Web UI** (`index.html`, `script.js`, `style.css`): live search, add, edit in a modal, and delete without page reloads, with status messages.
- **One shared data store**: both interfaces read and write `contacts.json`.
- **Validation**: names, phone numbers (at least 10 digits) and email addresses are checked before anything is saved; names are unique (case-insensitive).
- **Safe storage**: writes go to a temporary file that atomically replaces `contacts.json`; a corrupt file is moved aside to `contacts.json.corrupt` instead of being overwritten.
- **Documented API contract**: typed request/response schemas (`contactbook_schemas.py`), an OpenAPI 3.1 spec (`openapi.yaml`) and a usage guide (`API.md`), with structured error codes.
- **Accessibility**: labelled form fields, an `aria-live` status region, a keyboard-accessible edit dialog (focus trap, <kbd>Esc</kbd> to close), a responsive mobile layout and `prefers-reduced-motion` support.

## Architecture

```mermaid
flowchart LR
    T([Terminal user]) --> CLI["contact_book.py<br/>Contact + ContactBook"]
    B([Browser user]) --> UI["index.html + script.js + style.css"]
    UI -- "fetch /api/contacts (JSON)" --> API["contactbook_server.py<br/>Flask app factory"]
    API --> SCH["contactbook_schemas.py<br/>request validation"]
    API --> CFG["config.py<br/>settings from env vars"]
    CLI -- "atomic write" --> DB[("contacts.json")]
    API -- "atomic write" --> DB
    SPEC["openapi.yaml + API.md"] -. documents .-> API
```

The application uses `contacts.json` as the central data store for all contact information:

- The terminal application (`contact_book.py`) reads from and writes to this file directly through the `ContactBook` class. It re-reads the file before every operation, so changes made through the web UI are not overwritten.
- The Flask server (`contactbook_server.py`) accesses the same file through its API endpoints.
- The web frontend (`script.js` and `style.css`) runs in the browser, communicates with the Flask API, and updates the interface accordingly.

This design allows for flexible usage:

- Contacts can be managed entirely through the terminal interface.
- The Flask server can be started at any time to enable browser-based management.
- Both interfaces work with the same data without requiring migration or synchronization.

## Quick start

Requires Python 3.10 or newer.

### Terminal version

The terminal app has no third-party dependencies:

```bash
python contact_book.py
```

Follow the menu options to manage your contacts (list, add, search, update, delete).

### Web version

1. Install Flask and its dependencies:

   ```bash
   python -m pip install -r requirements.txt
   ```

2. Start the web server:

   ```bash
   python contactbook_server.py
   ```

3. Access the interface by opening your browser to <http://localhost:5000>.

The web interface lets you manage contacts visually, with all changes synced to the same `contacts.json` file used by the terminal version.

### Configuration

The server reads these optional environment variables (see `config.py`):

| Variable | Default | Purpose |
| --- | --- | --- |
| `CONTACTS_FILE` | `contacts.json` next to the code | Path of the JSON data file used by the server |
| `HOST` | `127.0.0.1` | Interface the server listens on |
| `PORT` | `5000` | Port the server listens on |
| `FLASK_DEBUG` | off | `1`, `true` or `yes` enables Flask debug mode |
| `CORS_ORIGINS` | `http://127.0.0.1:5000,http://localhost:5000` | Comma-separated origins allowed to call `/api/*` from another site |

The committed `contacts.json` contains fictional sample contacts (555-01xx numbers and `example.com` addresses).

## API summary

All endpoints return JSON. `POST` and `PUT` bodies must be sent as `application/json` with string `name`, `phone` and `email` fields. The full contract is in [openapi.yaml](openapi.yaml) (OpenAPI 3.1) and [API.md](API.md) has `curl` examples.

| Method | Path | Description | Success | Errors |
| --- | --- | --- | --- | --- |
| `GET` | `/api/contacts` | List all contacts | `200` `{ "success": true, "data": [...], "count": N }` | `500` |
| `POST` | `/api/contacts` | Create a contact | `200` `{ "success": true, "message": "Contact added" }` | `400`, `500` |
| `PUT` | `/api/contacts/{name}` | Update the contact with that name (case-insensitive) | `200` | `400`, `404`, `500` |
| `DELETE` | `/api/contacts/{name}` | Delete the contact with that name (case-insensitive) | `200` | `404`, `500` |

Errors share one shape:

```json
{
  "success": false,
  "code": "validation_error",
  "error": "Invalid email format",
  "details": [{"field": "email", "message": "must be a valid email address"}]
}
```

`code` is one of `invalid_json`, `validation_error`, `duplicate_contact` (HTTP 400), `not_found` (HTTP 404) or `storage_unavailable` (HTTP 500).

## Testing

Install the Flask runtime and the development tools (pytest, ruff, PyYAML):

```bash
python -m pip install -r requirements-dev.txt
```

Run the linter and the tests from the repository root:

```bash
python -m ruff check .
python -m pytest
```

Each test uses a contacts file under pytest's temporary directory, so the tracked `contacts.json` is not changed. The suite covers:

- `tests/test_contactbook_server.py`: every API endpoint, validation and error responses, corrupt-file recovery, failed writes, CORS and the web UI routes.
- `tests/test_contact_book_cli.py`: CLI validation, duplicates, search, recovery, and changes made by the server while the CLI is open.
- `tests/test_openapi_contract.py`: `openapi.yaml` matches the real routes and error codes.
- `tests/test_config.py`: configuration defaults and environment overrides.

GitHub Actions runs the same lint and test commands on Python 3.10, 3.12 and 3.13 for every push to `main` and every pull request (`.github/workflows/ci.yml`).

## Project structure

```text
.
├── contact_book.py            # Terminal app: Contact and ContactBook classes
├── contactbook_server.py      # Flask REST API and web UI routes (create_app)
├── contactbook_schemas.py     # Typed request/response schemas and validation
├── config.py                  # Settings read from environment variables
├── contacts.json              # Shared JSON data store (sample data)
├── index.html                 # Web UI markup (plus page-specific styles)
├── script.js                  # Web UI logic: fetch calls, rendering, edit modal
├── style.css                  # Web UI theme
├── openapi.yaml               # OpenAPI 3.1 contract
├── API.md                     # API usage guide with curl examples
├── requirements.txt           # Runtime dependencies (Flask, Flask-Cors)
├── requirements-dev.txt       # Runtime + test/lint dependencies
├── pyproject.toml             # ruff and pytest configuration
├── tests/                     # pytest suite
└── .github/workflows/ci.yml   # Continuous integration
```

## Code walkthrough

### 1. Project scope & overview

Original scope:

- Build a **contact book application for the terminal** that can:
  - Store contacts (name, phone, email) in a file
  - List, search, update, and delete contacts interactively

New features include a Flask REST API (`contactbook_server.py`) and a web interface built with JavaScript and CSS. The web UI supports live search, contact editing, and deletion without page reloads, status messages, and custom styles.

The terminal and web apps both use the same `contacts.json` file. Any changes made in one interface will appear in the other.

#### Data & files

- `contacts.json` – JSON array of contacts: each item has `name`, `phone`, `email`.
- Shared by:
  - Terminal app (`contact_book.py`)
  - Flask server (`contactbook_server.py`)

### 2. Terminal application (`contact_book.py`)

The terminal app is the core deliverable. It provides a text menu for managing contacts.

#### 2.1 Contact class

Handles individual contact objects with built-in validation.

- `__init__(self, name, phone, email)`
  - Removes unnecessary whitespace before storing inputs
  - Validates each field through helper methods during object creation
  - Raises `ValueError` if something's wrong, so bad data never gets stored
- `is_valid_name(name)`
  - Ensures the name field is not empty
  - Checks that the name contains only letters and spaces
  - Rejects entries with numbers, symbols, or special characters
- `is_valid_phone(phone)`
  - Removes formatting characters and counts remaining digits
  - Requires at least 10 digits for a valid phone number
  - Accepts various formats without enforcing country-specific rules
- `is_valid_email(email)`
  - Checks for basic email structure (user@domain) using a regex pattern
  - Filters out clearly malformed email addresses
- `to_dict(self)`
  - Returns contact data as a dictionary with name, phone, and email keys
  - Ensures consistent formatting for JSON serialization and API responses

#### 2.2 ContactBook class

This class handles saving contact data and runs the command-line interface.

- `__init__(self, contacts_file=CONTACTS_FILE)`
  - Stores the file path for `contacts.json`
  - Loads existing contacts into memory during initialization
- `load_contacts(self)`
  - Returns an empty list if the file doesn't exist (first-time execution)
  - Reads and parses `contacts.json`, returning a list of contact dictionaries (a `{"contacts": [...]}` wrapper is also accepted)
  - If the file is not valid contact JSON, moves it aside to `contacts.json.corrupt` (never overwriting earlier backups) and starts from an empty list
  - Centralizes file-reading logic for reuse across methods
- `reload(self)`
  - Re-reads the file before every operation so changes made through the web server are kept
- `save_contacts(self)`
  - Writes the current contact list to a temporary file in the same folder, flushes it to disk, then atomically replaces `contacts.json`
  - Persists all changes in a human-readable JSON format; an interrupted write never leaves a half-written file
- `add_contact(self, name, phone, email)`
  - Validates input by instantiating a `Contact` object
  - Performs case-insensitive duplicate checking by name
  - If validation passes and no duplicate exists:
    - Adds the contact to the in-memory list
    - Saves changes to the file (and undoes the in-memory change if saving fails)
    - Displays confirmation message
- `display_contacts(self)`
  - If the list is empty, it will display "No contacts found."
  - Otherwise, contacts are sorted alphabetically (case-insensitive) and displayed
  - Provides a formatted overview of all stored contacts
- `search_contact(self, query)`
  - Performs case-insensitive search across name, phone, and email fields
  - Displays all matching contacts or a "not found" message
  - Enables flexible keyword-based searching
- `update_contact(self, name)`
  - Locates contact using case-insensitive name matching
  - Prompts for new values, keeping existing data if the user presses Enter
  - Validates new input using `Contact` class validation rules and rejects renaming to another contact's name
  - Saves updated contact to file
- `delete_contact(self, name)`
  - Finds and removes contact using case-insensitive name matching, after a yes/no confirmation
  - Saves changes to the file after deletion
- `menu(self)`
  - Displays available operations (list, add, search, update, delete, exit)
  - Captures and returns user selection
  - Serves as the main navigation interface
- `run(self)`
  - Main application loop that:
    - Displays menu and captures user choice
    - Routes to the appropriate method based on selection
    - Handles exit gracefully; every change has already been saved when it was made
  - Coordinates the overall CLI workflow
- `if __name__ == "__main__":`
  - Entry point for direct script execution
  - Instantiates `ContactBook` and launches the application

### 3. Web backend (`contactbook_server.py`)

The web backend was not part of the original requirements. It uses the same data model to offer a REST API for the web interface, but it was added later.

#### 3.1 Configuration & setup

- `config.py` → `Config`
  - Determines the project directory and locates `contacts.json` in the same folder, unless `CONTACTS_FILE` is set
  - **Why:** This works no matter where the script runs from because it always points to the correct directory
- `create_app(config=None)`
  - Application factory: creates the Flask app, loads `Config`, and applies optional overrides (tests pass a temporary `CONTACTS_FILE`)
  - **Why:** Each test gets an isolated app and data file
- `CORS(app, resources={r"/api/*": {"origins": CORS_ORIGINS}})`
  - Enables Cross-Origin Resource Sharing for the listed origins only
  - **Why:** It allows a front end hosted on a different origin to call the API during development (add its origin to `CORS_ORIGINS`), without letting any website in the browser read or change your contacts

#### 3.2 Helper functions

- `_load_contacts() -> List[Dict]`
  - Similar logic to the terminal's `load_contacts`:
    - Returns an empty list if the file is missing.
    - Loads contact data from `contacts.json` as a list of dictionaries.
  - Moves a file that cannot be parsed aside to `contacts.json.corrupt` and returns an empty list.
  - **Why:** Single point where the server reads the contact data.
- `_save_contacts(contacts: List[Dict]) -> bool`
  - Updates the `contacts.json` file with the modified contact information using the same temporary-file-and-replace approach as the CLI.
  - Returns `True` on success, `False`, and logs an error on failure.
  - **Why:** Centralizes file writing and error handling for all routes.
- `_index_by_name(contacts, name)`
  - Returns the list index of the contact whose name matches (case-insensitive), or `-1`.
  - **Why:** Makes updates and deletions by name consistent.
- `_contact_request()` and `contactbook_schemas.parse_contact_request()`
  - Require a JSON body, reject unknown fields, and validate `name`, `phone` and `email`:
    - Email uses a regex.
    - Phone checks digit count.
  - **Why:** Ensures the web API enforces the same phone rule as the CLI and a similar email check, with field-level error details.
- `_api_error()`, `_validation_response()`, `_storage_error()`
  - Build the shared error shape (`success`, `code`, `error`, `details`).

#### 3.3 Routes (HTTP endpoints)

- `home()` → `GET /`
  - Serves the main HTML page (`index.html`)
  - Acts as the entry point for the web interface
- `js()` → `GET /script.js`
  - Delivers the JavaScript file to the browser
- `css()` → `GET /style.css`
  - Delivers the stylesheet to the browser

**API endpoints:**

- `api_list()` → `GET /api/contacts`
  - Retrieves all contacts by calling `_load_contacts()`
  - Then returns JSON response: `{ "success": true, "data": [...], "count": N }`
  - The complete contact list is sent back to the frontend
- `api_add()` → `POST /api/contacts`
  - Accepts new contact information in JSON format from the request body
  - Extracts and cleans the name, phone, and email fields
  - Validates input through the request schema
  - Checks for duplicate contact names
  - Adds valid contacts to the list and persists changes
  - Returns appropriate HTTP status codes: 200 for success, 400 for invalid input or a duplicate name (`duplicate_contact`), 500 if storage fails
- `api_update(name)` → `PUT /api/contacts/<name>`
  - Locates existing contact by name (case-insensitive matching)
  - Reads updated fields from the JSON request body
  - The new data is validated before applying changes
  - Saves modifications and returns a success confirmation
  - In case the specific contact is missing, it returns 404
- `api_delete(name)` → `DELETE /api/contacts/<name>`
  - Removes contact matching the provided name (case-insensitive)
  - Returns 404 if no matching contact is found
  - Saves updated list and confirms successful deletion

**Server initialization:**

- `if __name__ == "__main__":`
  - Displays startup information, including file paths and data file status
  - Launches the Flask development server on `HOST:PORT` (default `127.0.0.1:5000`); debug mode only when `FLASK_DEBUG` is set

### 4. Web frontend – JavaScript (`script.js`)

The JavaScript file connects to the Flask API and manages the UI.

#### 4.1 Initialization

- `API_BASE` constant defines the base path (`'/api'`) for all API requests
- `DOMContentLoaded` event listener ensures the script executes after the page loads
  - Initializes an in-memory contacts array
  - Tracks which contact is being edited via `editingContactName`
  - Caches references to DOM elements (forms, lists, buttons, counters, modal fields)

#### 4.2 Utility functions

`showMessage(text, type)` displays status notifications in an `aria-live` region so screen readers announce them. `fmtTime` formats dates. `updateLastUpdated` refreshes the timestamp.

`escapeHtml(str)` sanitizes user input to prevent HTML injection.

#### 4.3 Contact filtering and display

- `filterContacts(query)`
  - When the search query is empty, all contacts are returned.
  - Carries out case-insensitive matching against the email, phone, and name fields
  - Enables the live search functionality
- `render(list)`
  - Clears and rebuilds the contact list display
  - When the list is empty, a "No contacts found" notice appears
  - Creates DOM elements for each contact, including:
    - Contact information (name, phone, email)
    - Action buttons (Edit and Delete) with descriptive `aria-label`s
  - Updates the contact counter to reflect search results

#### 4.4 API communication

All API functions use the fetch API and refresh the UI by calling `loadContacts()` after successful operations.

- `loadContacts()`
  - Sends GET request to `/api/contacts`
  - Handles multiple response formats for compatibility
  - Updates the local contacts array and triggers re-rendering
  - Updates the timestamp and displays status messages
- `addContact(payload)`
  - Sends a POST request with contact data
  - Validates server response
  - Refreshes the contact list and shows confirmation on success
- `updateContact(name, payload)`
  - Sends a PUT request to update a specific contact
  - Reloads contacts and displays a success message
- `delContact(name)`
  - Prompts for user confirmation before deletion
  - Sends a DELETE request for the specified contact
  - Refreshes the list and confirms deletion

#### 4.5 Modal and event handling

- `openEdit(contact)`
  - Stores the contact name being edited
  - Populates the edit form with current contact data
  - Displays the modal by adding the `active` CSS class and moves focus to the name field
- `closeEditModal()`
  - Clears the editing state
  - Hides the modal by removing the `active` class and returns focus to the button that opened it
- `setupEventListeners()`
  - Attaches event handlers for:
    - Add contact form submission (validates and calls `addContact`)
    - Search input changes (filters and re-renders contacts)
    - Refresh button (reloads contact data)
    - Edit form submission (validates and calls `updateContact`)
    - Modal close actions (button click, background click and the <kbd>Esc</kbd> key)
    - Keeping <kbd>Tab</kbd> focus inside the open modal

**Application initialization:**

- Registers all event listeners
- Loads initial contact data
- Sets current timestamp
- Establishes a 60-second interval to keep the timestamp current

### 5. Styling (`style.css`)

The CSS file handles the visual presentation of the web application; `index.html` adds page-specific styles in a `<style>` block.

**Key features:**

- Defines a color scheme using CSS custom properties (CSS variables in `:root`)
- Implements a dark theme with a card-based layout and centered container
- Styles core UI elements, including headers, cards, buttons, and input fields
- Formats contact list rows with their associated action buttons
- Provides visual feedback through styled status messages (success, error, warning)
- Designs the edit modal with overlay and content container
- Includes responsive adjustments to maintain usability on smaller screens, visible keyboard focus outlines, and reduced motion when the user prefers it

### Known limitations

- The CLI is stricter than the API: it only accepts names made of letters and spaces, and its email pattern rejects characters such as `+`. A contact such as "O'Brien" or `ana+work@example.com` created in the browser is listed in the terminal, but its name or email must be changed there before the CLI will save an edit.
- The CLI and server coordinate through the file system without a lock; simultaneous writes from both at the same instant can still overwrite each other.
