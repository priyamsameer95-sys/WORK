"""Validate Clerk sessions on the intended application origin."""
import base64
import json
import re
from contextlib import closing
from http.client import HTTPException, HTTPSConnection

import jwt

from .publication import valid_email


KEYCHAIN_SERVICE = 'Common Indices - Clerk development'
LOGIN_PROXY = 'https://commonindices.com/auth'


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
        # The production issuer is a stable identity, not a public DNS record.
        # Fetch keys only from this instance, never from URLs in session claims.
        if not development and secret:
            self.keys = jwt.PyJWKClient("https://api.clerk.com/v1/jwks", timeout=5,
                                        headers={"Authorization": "Bearer " + secret})
        else:
            self.keys = jwt.PyJWKClient(self.issuer + "/.well-known/jwks.json", timeout=5)

    def identify(self, authorization, origin):
        if not authorization.startswith('Bearer ') or len(authorization) > 8192:
            return None
        token = authorization[7:]
        try:
            key = self.keys.get_signing_key_from_jwt(token)
            issuers = [self.issuer, self.proxy_url] if self.proxy_url else [self.issuer]
            claims = jwt.decode(token, key.key, algorithms=['RS256'], issuer=issuers, leeway=3,
                                options={'require': ['exp', 'nbf', 'iat', 'sub', 'sid', 'azp']})
        except jwt.PyJWKClientConnectionError:
            raise
        except (jwt.PyJWTError, TypeError, ValueError):
            return None
        if (claims['azp'] != origin or claims.get('sts', 'active') != 'active'
                or not isinstance(claims['sid'], str) or not claims['sid'].startswith('sess_')
                or not isinstance(claims['sub'], str)
                or not re.fullmatch(r'user_[a-zA-Z0-9]+', claims['sub'])):
            return None
        return claims['sub']

    def verified_email(self, owner):
        # Only the authenticated user ID determines the request. Generic email_verified
        # claims do not identify which address on the account was verified.
        secret = self._secret
        if not secret or not re.fullmatch(r'user_[a-zA-Z0-9]+', owner):
            return None
        try:
            with closing(HTTPSConnection('api.clerk.com', timeout=6)) as conn:
                conn.request('GET', '/v1/users/' + owner, headers={'Authorization': 'Bearer ' + secret})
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
