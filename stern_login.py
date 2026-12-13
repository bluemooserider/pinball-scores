"""Stern Insider Connected login for bridge.py (ported from brombomb/stern-home-leaderboard)."""

import base64
import hashlib
import re
import secrets
from urllib.parse import parse_qs, quote, urlparse

import requests

PROJECT_ID = "P3HEU9eRz5zrjI8c28n88adIDzyI"
AUTH_HOST = "https://auth.sternpinball.com"
REDIRECT_URI = "https://insider.sternpinball.com/auth/callback"
FLOW_ID = "prd-sign-in-or-up"
DEFAULT_FLOW_VERSION = 4
DEFAULT_COMPONENTS_VERSION = "3.27.2"
DEFAULT_INTERACTION_ID = "AMeyg_7npF"
API_BASE = "https://cms.prd.sternpinball.io/api/v1/portal"
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36")
TIMEOUT = 30


def b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def flow_config(session):
    version, components = DEFAULT_FLOW_VERSION, DEFAULT_COMPONENTS_VERSION
    try:
        r = session.get(f"{AUTH_HOST}/pages/{PROJECT_ID}/v2-beta/config.json",
                        timeout=TIMEOUT)
        if r.ok:
            cfg = r.json()
            v = (cfg.get("flows") or {}).get(FLOW_ID, {}).get("version")
            if v is not None:
                version = v
            components = cfg.get("componentsVersion") or components
    except (requests.RequestException, ValueError):
        pass
    return version, components


def interaction_id(session, screen_id):
    if not screen_id:
        return DEFAULT_INTERACTION_ID
    try:
        r = session.get(f"{AUTH_HOST}/pages/{PROJECT_ID}/v2-beta/{screen_id}.html",
                        timeout=TIMEOUT)
        if r.ok:
            m = re.search(r'<descope-button\b[^>]*\bauto-submit="true"[^>]*>', r.text, re.I)
            if m:
                idm = re.search(r'\bid="([^"]+)"', m.group(0), re.I)
                if idm:
                    return idm.group(1)
    except requests.RequestException:
        pass
    return DEFAULT_INTERACTION_ID


def login(email: str, password: str) -> str:
    """Return a Stern access token."""
    s = requests.Session()
    s.headers["User-Agent"] = UA
    version, components = flow_config(s)

    verifier = b64url(secrets.token_bytes(32))
    challenge = b64url(hashlib.sha256(verifier.encode()).digest())
    state = secrets.token_hex(16)

    # 1. Authorize (PKCE S256)
    auth_url = (f"{AUTH_HOST}/oauth2/v1/{PROJECT_ID}/authorize?client_id={PROJECT_ID}"
                f"&redirect_uri={quote(REDIRECT_URI, safe='')}&response_type=code"
                f"&scope=openid&state={state}&code_challenge={challenge}"
                f"&code_challenge_method=S256&flow={FLOW_ID}")
    r = s.get(auth_url, allow_redirects=False, timeout=TIMEOUT)
    loc = r.headers.get("location")
    if not loc:
        raise RuntimeError(f"authorize step returned no redirect (HTTP {r.status_code})")
    state_id = parse_qs(urlparse(loc).query).get("state_id", [None])[0]
    if not state_id:
        raise RuntimeError("authorize step returned no state_id")

    flow_headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {PROJECT_ID}",
        "x-descope-project-id": PROJECT_ID,
        "x-descope-auth-hosting": "1",
        "Referer": loc,
    }

    # 2. Start the sign-in flow
    r = s.post(f"{AUTH_HOST}/v1/flow/start", headers=flow_headers, timeout=TIMEOUT,
               json={
                   "flowId": FLOW_ID,
                   "options": {
                       "baseUrl": AUTH_HOST,
                       "oidcIdpStateId": state_id,
                       "ssoAppId": "descope-default-oidc",
                       "oidcErrorRedirectUri": REDIRECT_URI,
                   },
                   "flowVersions": {FLOW_ID: version},
                   "componentsVersion": components,
                   "input": {"origin": AUTH_HOST},
               })
    if not r.ok:
        raise RuntimeError(f"sign-in flow start failed (HTTP {r.status_code})")
    start = r.json()
    nonce = r.headers.get("x-descope-flow-nonce")
    next_headers = dict(flow_headers)
    if nonce:
        next_headers["x-descope-flow-nonce"] = nonce

    # 3. Submit email + password
    r = s.post(f"{AUTH_HOST}/v1/flow/next", headers=next_headers, timeout=TIMEOUT,
               json={
                   "executionId": start.get("executionId"),
                   "stepId": start.get("stepId") or "1",
                   "interactionId": interaction_id(s, (start.get("screen") or {}).get("id")),
                   "version": version,
                   "componentsVersion": components,
                   "input": {"email": email, "password": password, "origin": AUTH_HOST},
               })
    try:
        nxt = r.json()
    except ValueError:
        nxt = {}
    if not r.ok or nxt.get("error"):
        msg = (((nxt.get("screen") or {}).get("state") or {}).get("errorText")
               or (nxt.get("error") or {}).get("message")
               or f"HTTP {r.status_code}")
        hint = "" if "@" in email else " (STERN_EMAIL must be your account email address)"
        raise RuntimeError(f"Stern rejected the login: {msg}{hint}")
    redirect = (nxt.get("redirect") or {}).get("url")
    if not redirect:
        raise RuntimeError("login returned no redirect URL (Stern may need a code or captcha)")
    code = parse_qs(urlparse(redirect).query).get("code", [None])[0]
    if not code:
        raise RuntimeError("login redirect had no authorization code")

    # 4. Exchange the code for a token
    r = s.post(f"{AUTH_HOST}/oauth2/v1/{PROJECT_ID}/token", timeout=TIMEOUT, data={
        "grant_type": "authorization_code",
        "client_id": PROJECT_ID,
        "redirect_uri": REDIRECT_URI,
        "code": code,
        "code_verifier": verifier,
    })
    if not r.ok:
        raise RuntimeError(f"token exchange failed (HTTP {r.status_code})")
    token = r.json().get("access_token")
    if not token:
        raise RuntimeError("token exchange returned no access token")
    return token
