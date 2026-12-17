"""Thin client for the Kipps public API.

Only endpoints and fields that exist in Kipps_AI_API_v1.yaml are used:
  contacts   GET/POST /api/v1/contacts/contacts/ , PATCH /api/v1/contacts/contacts/{id}/
  fields     POST /api/v1/contacts/custom-fields/   tags: POST /api/v1/contacts/tags/
  whatsapp   POST /integrations/external/whatsapp/send-template/
  workflow   POST /campaign/webhook/{campaign_uuid}/inbound/
NOT in the spec (so configurable / verified by `manage.py kipps_check`): base URL, exact Authorization format.
"""
import logging
import re

import requests
from django.conf import settings

log = logging.getLogger(__name__)

CONTACTS = "/api/v1/contacts/contacts/"
CUSTOM_FIELDS = "/api/v1/contacts/custom-fields/"
TAGS = "/api/v1/contacts/tags/"
SEND_TEMPLATE = "/integrations/external/whatsapp/send-template/"
WORKFLOW_INBOUND = "/campaign/webhook/{uuid}/inbound/"


class KippsError(Exception):
    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


def configured() -> bool:
    return bool(settings.KIPPS_BASE_URL and settings.KIPPS_API_KEY)


def kipps_phone(phone: str) -> str:
    digits = re.sub(r"\D", "", phone)
    return "+" + digits if settings.KIPPS_PHONE_STYLE == "e164" else digits


def _request(method, path, json=None, params=None):
    if not configured():
        raise KippsError("Kipps is not configured (KIPPS_BASE_URL / KIPPS_API_KEY missing).")
    url = settings.KIPPS_BASE_URL + path
    prefix = (settings.KIPPS_AUTH_PREFIX or "").strip()
    auth_header = f"{prefix} {settings.KIPPS_API_KEY}" if prefix else settings.KIPPS_API_KEY
    headers = {"Authorization": auth_header, "Content-Type": "application/json"}
    try:
        r = requests.request(method, url, json=json, params=params, headers=headers, timeout=settings.KIPPS_TIMEOUT_SECONDS)
    except requests.RequestException as e:
        raise KippsError(f"Network error calling Kipps: {e.__class__.__name__}") from e
    if not r.ok:
        raise KippsError(f"Kipps {method} {path} -> {r.status_code}: {r.text[:300]}", status=r.status_code)
    if not r.content:
        return {}
    try:
        return r.json()
    except ValueError:
        return {}


def _results(data):
    return data.get("results", []) if isinstance(data, dict) else (data or [])


def find_contact(phone):
    digits = re.sub(r"\D", "", phone)
    for c in _results(_request("GET", CONTACTS, params={"search": digits[-10:], "page_size": 20})):
        if re.sub(r"\D", "", c.get("phone_number") or "")[-10:] == digits[-10:]:
            return c
    return None


def upsert_contact(phone, first_name, last_name, tags, custom_fields, contact_id=None, source="WHATSAPP"):
    body = {"first_name": first_name, "last_name": last_name, "tags": tags, "custom_fields": custom_fields}
    if contact_id:
        try:
            return _request("PATCH", f"{CONTACTS}{contact_id}/", json=body)
        except KippsError as e:
            if e.status != 404:
                raise
    existing = find_contact(phone)
    if existing:  # phone_number is Kipps' unique key, so this prevents duplicate contacts
        return _request("PATCH", f"{CONTACTS}{existing['id']}/", json=body)
    return _request("POST", CONTACTS, json={**body, "phone_number": kipps_phone(phone), "source": source})


def send_template(to_phone, template_name, parameters=None):
    body = {"to": kipps_phone(to_phone), "template_name": template_name, "parameters": parameters or []}
    if settings.KIPPS_WHATSAPP_AGENT_UUID:
        body["agent_uuid"] = settings.KIPPS_WHATSAPP_AGENT_UUID
    return _request("POST", SEND_TEMPLATE, json=body)


def trigger_workflow(contact_payload):
    """Start a Workflow Builder run through the API/Webhook trigger node (optional)."""
    if not settings.KIPPS_WORKFLOW_CAMPAIGN_UUID:
        raise KippsError("KIPPS_WORKFLOW_CAMPAIGN_UUID not set.")
    return _request("POST", WORKFLOW_INBOUND.format(uuid=settings.KIPPS_WORKFLOW_CAMPAIGN_UUID), json=contact_payload)


def create_custom_field(name, type_, options=None):
    body = {"name": name, "type": type_}
    if options:
        body["options"] = options
    return _request("POST", CUSTOM_FIELDS, json=body)


def create_tag(name):
    return _request("POST", TAGS, json={"name": name})


def ping():
    return _request("GET", CONTACTS, params={"page_size": 1})
