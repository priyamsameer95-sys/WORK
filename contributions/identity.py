"""Validate Clerk sessions on the intended application origin."""
import base64
import json
import logging
import re
import ssl
from contextlib import closing
from http.client import HTTPException, HTTPSConnection

import certifi
import jwt

from .publication import valid_email


KEYCHAIN_SERVICE = 'Common Indices - Clerk development'
LOGIN_PROXY = 'https://commonindices.com/auth'
HEADERS = {"User-Agent": "CommonIndices/1.0 (+https://commonindices.com/contribute)", "Accept": "application/json"}
LOG = logging.getLogger(__name__)


def development_secret(issuer):
    """Read only the preview's own entry. No external keyring providers."""
    from keyring.backends.macOS import Keyring
    secret = Keyring().get_password(KEYCHAIN_SERVICE, issuer)
    if not secret or not re.fullmatch(r'sk_test_[A-Za-z0-9_-]+', secret):
        raise ValueError('Missing Clerk development credential in macOS Keychain.')
    return secret


class Clerk:
    def __init__(self, key, secret="", *, development=False):
        stage = "test" if development else "live"
        prefix = f"pk_{stage}_"
        if not re.fullmatch(prefix + r"[A-Za-z0-9_-]+", key or ""):
            raise ValueError("Expected a Clerk publishable key for this environment")
        try:
            encoded = key[len(prefix):]
            domain = base64.urlsafe_b64decode(encoded + "===").decode()
        except (ValueError, UnicodeError) as error:
            raise ValueError("Malformed Clerk publishable key") from error
        host = domain.removesuffix("$")
        hostname = r"[a-z0-9-]+\.clerk\.accounts\.dev" if development else r"clerk\.commonindices\.com"
        if not domain.endswith("$") or not re.fullmatch(hostname, host):
            raise ValueError("Unexpected Clerk Frontend API domain")
        if secret and not re.fullmatch(f"sk_{stage}_" + r"[A-Za-z0-9_-]+", secret):
            raise ValueError("Expected a Clerk secret key for this environment")
        self.key, self.issuer = key, "https://" + host
        self.proxy_url = "" if development else LOGIN_PROXY
        self._secret = secret
        self.configured_for_publication = bool(secret) or development
        # Use the instance's public JWKS advertised by its OpenID configuration.
        # The production endpoint is fixed. Neither request headers nor token
        # claims may select it. No backend credential is sent to the proxy.
        self.tls = ssl.create_default_context(cafile=certifi.where())
        self.keys = jwt.PyJWKClient((self.proxy_url or self.issuer) + "/.well-known/jwks.json",
                                    timeout=7, headers=HEADERS, ssl_context=self.tls)

    def has_signing_key(self):
        return any(key.algorithm_name == "RS256" for key in self.keys.get_signing_keys())

    def identify(self, authorization, origin):
        claims = self.verified_claims(authorization, origin)
        return claims["sub"] if claims else None

    def verified_claims(self, authorization, origin):
        if not authorization.startswith('Bearer ') or len(authorization) > 8192:
            return None
        token = authorization[7:]
        try:
            key = self.keys.get_signing_key_from_jwt(token)
            issuers = [self.issuer, self.proxy_url] if self.proxy_url else [self.issuer]
            claims = jwt.decode(token, key.key, algorithms=['RS256'], issuer=issuers, leeway=3,
                                options={'require': ['exp', 'nbf', 'iat', 'sub', 'sid', 'azp']})
        except jwt.PyJWKClientConnectionError as exc:
            cause = exc.__cause__
            LOG.warning("Session public keys unavailable: %s HTTP %s",
                        type(cause).__name__, getattr(cause, "code", "-"))
            raise
        except (jwt.PyJWTError, TypeError, ValueError):
            return None
        if (claims['azp'] != origin or claims.get('sts', 'active') != 'active'
                or not isinstance(claims['sid'], str) or not claims['sid'].startswith('sess_')
                or not isinstance(claims['sub'], str)
                or not re.fullmatch(r'user_[a-zA-Z0-9]+', claims['sub'])):
            return None
        return claims

    def verified_email(self, owner):
        # Only the authenticated user ID determines the request. Generic email_verified
        # claims do not identify which address on the account was verified.
        secret = self._secret
        if not secret or not re.fullmatch(r'user_[a-zA-Z0-9]+', owner):
            return None
        try:
            with closing(HTTPSConnection('api.clerk.com', timeout=6, context=self.tls)) as conn:
                conn.request('GET', '/v1/users/' + owner, headers={**HEADERS, 'Authorization': 'Bearer ' + secret})
                response = conn.getresponse()
                if response.status != 200:
                    return None
                user = json.loads(response.read(1_048_576))
        except (HTTPException, OSError, ValueError):
            return None
        if not isinstance(user, dict) or user.get('id') != owner or user.get('banned'):
            return None
        primary = user.get('primary_email_address_id')
        entries = user.get('email_addresses')
        if not primary or not isinstance(entries, list):
            return None
        for entry in entries:
            if not isinstance(entry, dict) or entry.get('id') != primary:
                continue
            verification = entry.get('verification')
            if not isinstance(verification, dict) or verification.get('status') != 'verified':
                return None
            address = entry.get('email_address')
            if valid_email(address):
                return address
        return None
