from __future__ import annotations

import os
from string import Template
from typing import Any


def _render_value(value: Any, context: dict[str, str]) -> Any:
    if isinstance(value, str):
        # Safe-ish string substitution: only ${var} placeholders are substituted.
        return Template(value).safe_substitute(context)
    if isinstance(value, list):
        return [_render_value(v, context) for v in value]
    if isinstance(value, dict):
        return {k: _render_value(v, context) for k, v in value.items()}
    return value


def build_request_from_templates(
    *,
    headers_template: dict[str, Any] | None,
    body_template: dict[str, Any] | None,
    personnummer: str,
    first_name: str,
    last_name: str,
    company_name: str,
    organisation_number: str,
    secret_key_name: str,
) -> tuple[dict[str, str], dict[str, Any]]:
    full_name = (f"{first_name} {last_name}").strip()
    secret = os.environ.get(secret_key_name, "") if secret_key_name else ""

    context = {
        "personnummer": personnummer or "",
        "first_name": first_name or "",
        "last_name": last_name or "",
        "full_name": full_name,
        "company_name": company_name or "",
        "organisation_number": organisation_number or "",
        "secret": secret,
    }

    rendered_headers = _render_value(headers_template or {}, context)
    rendered_body = _render_value(body_template or {}, context)

    # normalize headers to str->str
    headers: dict[str, str] = {str(k): str(v) for k, v in (rendered_headers or {}).items()}
    body: dict[str, Any] = rendered_body if isinstance(rendered_body, dict) else {}
    return headers, body

