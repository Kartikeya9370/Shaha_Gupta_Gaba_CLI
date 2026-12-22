"""Keep openapi.yaml in step with the routes and error codes the server really has."""

import re
from pathlib import Path

import pytest
import yaml

from contactbook_schemas import parse_contact_request
from contactbook_server import create_app

ROOT = Path(__file__).resolve().parent.parent
HTTP_METHODS = {"get", "post", "put", "patch", "delete"}


@pytest.fixture(scope="module")
def spec():
    return yaml.safe_load((ROOT / "openapi.yaml").read_text(encoding="utf-8"))


def documented_operations(spec):
    return {
        (path, method.upper())
        for path, item in spec["paths"].items()
        for method in item
        if method in HTTP_METHODS
    }


def implemented_operations():
    app = create_app({"TESTING": True})
    operations = set()
    for rule in app.url_map.iter_rules():
        if not rule.rule.startswith("/api/"):
            continue
        path = re.sub(r"<(?:\w+:)?(\w+)>", r"{\1}", rule.rule)
        operations |= {(path, method) for method in rule.methods - {"HEAD", "OPTIONS"}}
    return operations


def test_every_api_route_is_documented_and_vice_versa(spec):
    assert implemented_operations() == documented_operations(spec)


def test_error_codes_used_by_server_are_documented(spec):
    source = (ROOT / "contactbook_server.py").read_text(encoding="utf-8")
    used = set(re.findall(r'_api_error\(\s*"(\w+)"', source))
    used |= set(re.findall(r'code="(\w+)"', source))
    documented = set(spec["components"]["schemas"]["ErrorResponse"]["properties"]["code"]["enum"])
    assert used, "no error codes found in server source"
    assert used <= documented


def test_documented_request_example_is_valid(spec):
    example = spec["paths"]["/api/contacts"]["post"]["requestBody"]["content"]["application/json"]["example"]
    payload, issues = parse_contact_request(example)
    assert issues == []
    assert payload is not None
