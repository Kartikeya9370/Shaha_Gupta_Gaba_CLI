"""Typed request and response contracts for the Contact Book API."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal, TypedDict


@dataclass(frozen=True)
class FieldError:
    field: str
    message: str


@dataclass(frozen=True)
class ContactRequest:
    name: str
    phone: str
    email: str


class ContactRecord(TypedDict):
    name: str
    phone: str
    email: str


class ContactListResponse(TypedDict):
    success: Literal[True]
    data: list[ContactRecord]
    count: int


class SuccessResponse(TypedDict):
    success: Literal[True]
    message: str


class ErrorResponse(TypedDict):
    success: Literal[False]
    code: str
    error: str
    details: list[dict[str, str]]


def parse_contact_request(value: object) -> tuple[ContactRequest | None, list[FieldError]]:
    """Validate a JSON payload and return typed contact fields or field-level issues."""
    if not isinstance(value, dict):
        return None, [FieldError(field="$", message="must be a JSON object")]

    errors: list[FieldError] = []
    normalized: dict[str, str] = {}
    for field in sorted(set(value) - {"name", "phone", "email"}):
        errors.append(FieldError(field=str(field), message="is not allowed"))
    for field in ("name", "phone", "email"):
        raw_value = value.get(field)
        if not isinstance(raw_value, str):
            errors.append(FieldError(field=field, message="must be a string"))
            continue
        normalized[field] = raw_value.strip()
        if not normalized[field]:
            errors.append(FieldError(field=field, message="is required"))

    if errors:
        return None, errors

    phone = normalized["phone"]
    if sum(character.isdigit() for character in phone) < 10:
        errors.append(FieldError(field="phone", message="must contain at least 10 digits"))

    email = normalized["email"]
    if re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) is None:
        errors.append(FieldError(field="email", message="must be a valid email address"))

    if errors:
        return None, errors

    return ContactRequest(**normalized), []
