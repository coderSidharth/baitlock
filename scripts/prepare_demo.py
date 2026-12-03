"""Populate only the launcher's demo account through the real local API."""
import json
import os
import secrets
import sys
from pathlib import Path

import requests

BASE = "http://127.0.0.1:8000/api/v1"
SAFE_URL = "https://example.com"
SUSPICIOUS_URL = "http://example.com@signin.demo.invalid/login"
BLOCKED_DOMAIN = "blocked.demo.invalid"


def prepare_demo(session, account_path: Path, *, show_credentials=True):
    if account_path.exists():
        account = json.loads(account_path.read_text())
    else:
        account = {"email": "demo@baitlock.example.com", "password": secrets.token_urlsafe(18)}
        with open(account_path, "x", opener=lambda path, flags: os.open(path, flags, 0o600)) as file:
            file.write(json.dumps(account, indent=2) + "\n")

    def request(method, path, **kwargs):
        response = session.request(method, BASE + path, timeout=30, **kwargs)
        response.raise_for_status()
        return response.json()

    # Registration may already exist on a second run; login still verifies ownership.
    registration = session.post(BASE + "/auth/register", json={**account, "full_name": "Baitlock Demo"}, timeout=30)
    if registration.status_code != 400:
        registration.raise_for_status()
    token = request("POST", "/auth/login", json=account)["access_token"]
    session.headers["Authorization"] = "Bearer " + token
    # Restore only the two built-in examples after a previous rehearsal.
    for domain in ["example.com", "signin.demo.invalid"]:
        for kind in ["whitelist", "blocklist"]:
            request("DELETE", "/phishing/" + kind, params={"domain": domain})
    request("POST", "/phishing/blocklist", json={"domain": BLOCKED_DOMAIN})
    # Existing demo history is retained. Seed only an empty account.
    if request("GET", "/events")["total"] == 0:
        for url, expected_tiers in [
            (SAFE_URL, {"safe"}),
            (SUSPICIOUS_URL, {"high", "critical"}),
            ("https://" + BLOCKED_DOMAIN, {"critical"}),
        ]:
            result = request("POST", "/phishing/check", json={"url": url, "fast_mode": True})
            assert result["tier"] in expected_tiers, (url, result)
            print(f"URL check: {result['verdict']} ({result['final_score']}/100) — {url}")
        for transaction, expected_tier in [
            ({"amount": 42.5, "velocity": 1, "hour": 14, "geo_distance": 8}, "safe"),
            ({"amount": 350, "velocity": 2, "hour": 23, "geo_distance": 5500}, "moderate"),
            ({"amount": 15000, "velocity": 25, "hour": 3, "geo_distance": 6000}, "critical"),
        ]:
            result = request("POST", "/fraud/score", json={"transaction": transaction})
            assert result["tier"] == expected_tier, result
            print(f"Transaction check: {result['verdict']} ({result['final_score']}/100)")
    # Do not leave a setup session consuming one of the account's ten session slots.
    response = session.post(BASE + "/auth/logout", timeout=30)
    response.raise_for_status()
    if show_credentials:
        print("\nDemo login (local demo database only):")
        print("Email:", account["email"])
        print("Password:", account["password"])
    return account


if __name__ == "__main__":
    with requests.Session() as session:
        session.trust_env = False
        prepare_demo(session, Path(sys.argv[1]))
