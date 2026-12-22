# Contact Book API

The Flask API runs at `http://127.0.0.1:5000`. Start it with:

```bash
python contactbook_server.py
```

The OpenAPI 3.1 contract is in [openapi.yaml](openapi.yaml). Request validation is implemented by [contactbook_schemas.py](contactbook_schemas.py); this document describes the contract and is not generated at runtime.

## Validation errors

A malformed JSON body or invalid contact returns HTTP 400 with a stable error code and field-level details. The human-readable `error` string remains for compatibility with the current browser client.

```json
{
  "success": false,
  "code": "validation_error",
  "error": "Invalid email format",
  "details": [
    {"field": "email", "message": "must be a valid email address"}
  ]
}
```

`POST` and `PUT` bodies must be sent with `Content-Type: application/json`; other content types return HTTP 400 with code `invalid_json`. Cross-origin browser access to `/api/*` is limited to the origins in the `CORS_ORIGINS` environment variable (comma-separated, default `http://127.0.0.1:5000,http://localhost:5000`).

Contact requests require string `name`, `phone`, and `email` fields. Phone values must contain at least ten digits; punctuation is allowed. Duplicate names return HTTP 400, missing contacts return HTTP 404, and storage failures return HTTP 500.

## Examples

```bash
curl http://127.0.0.1:5000/api/contacts

curl -X POST http://127.0.0.1:5000/api/contacts \
  -H 'Content-Type: application/json' \
  -d '{"name":"Ada Lovelace","phone":"+33 6 12 34 56 78","email":"ada@example.com"}'

curl -X PUT http://127.0.0.1:5000/api/contacts/Ada%20Lovelace \
  -H 'Content-Type: application/json' \
  -d '{"name":"Ada Lovelace","phone":"+33 6 12 34 56 78","email":"ada@example.com"}'

curl -X DELETE http://127.0.0.1:5000/api/contacts/Ada%20Lovelace
```
