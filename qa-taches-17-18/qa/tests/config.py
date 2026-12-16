"""Configuration des tests : routes du contrat, seuils, jeu de données.

Pour viser le VRAI backend :  API_BASE_URL=http://localhost:5000  python -m unittest discover -s tests -v
Si les routes réelles diffèrent, ne modifier QUE le dictionnaire ROUTES ci-dessous.
"""
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEED = json.loads((ROOT / "fixtures" / "seed_test_data.json").read_text(encoding="utf-8"))
PASSWORD = SEED["password"]

BASE_URL = os.getenv("API_BASE_URL")            # absent => API de référence (reference_api/app.py)
RESET_URL = os.getenv("API_RESET_URL")          # POST optionnel qui recharge fixtures/seed_test_data.json
PERF_P95_MS = float(os.getenv("PERF_P95_MS", "500"))
PERF_RUNS = int(os.getenv("PERF_RUNS", "30"))
EXPECT_SECURE_COOKIE = os.getenv("EXPECT_SECURE_COOKIE", "1") == "1"
AUTH_COOKIE = os.getenv("AUTH_COOKIE_NAME", "access_token")

ROUTES = {
    "login": "/api/auth/login",
    "me": "/api/auth/me",
    "stats": "/api/admin/stats",
    "publish_memoire": "/api/admin/memoires/{id}/publish",
    "registrations": "/api/admin/registrations",
    "registration_validate": "/api/admin/registrations/{id}/validate",
    "registration_refuse": "/api/admin/registrations/{id}/refuse",
    "accounts": "/api/admin/accounts",
    "account_roles": "/api/admin/accounts/{id}/roles",
    "account_deactivate": "/api/admin/accounts/{id}/deactivate",
    "account_delete": "/api/admin/accounts/{id}",
    "audit_log": "/api/admin/audit-log",
}


def user(key):
    return next(u for u in SEED["users"] if u["key"] == key)
