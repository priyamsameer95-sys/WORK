"""End-to-end checks of the session verifier with a disposable, offline signing key."""
import base64
import ssl
from time import time
from unittest import TestCase
from unittest.mock import patch

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

from .identity import Clerk, LOGIN_PROXY


class Sessions(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.test_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        cls.public = jwt.algorithms.RSAAlgorithm.to_jwk(cls.test_key.public_key(), as_dict=True)
        cls.public.update(kid="test", alg="RS256", use="sig")

    def setUp(self):
        domain = base64.urlsafe_b64encode(b"clerk.commonindices.com$").decode().rstrip("=")
        self.auth = Clerk("pk_live_" + domain, "sk_live_fixture")
        self.origin = "https://commonindices.com"

    def test_production_public_keys_use_trusted_proxy_without_credentials(self):
        self.assertEqual(self.auth.keys.uri, self.origin + "/auth/.well-known/jwks.json")
        self.assertNotIn("Authorization", self.auth.keys.headers)
        self.assertTrue(self.auth.tls.check_hostname)
        self.assertEqual(self.auth.tls.verify_mode, ssl.CERT_REQUIRED)

    def test_verified_session_is_bound_to_the_site_and_account(self):
        now = int(time())
        claims = dict(sid="sess_Test", sub="user_Test", azp=self.origin, iss=LOGIN_PROXY,
                      nbf=now, iat=now, exp=now + 60, sts="active")
        def identify(**updates):
            token = jwt.encode({**claims, **updates}, self.test_key, algorithm="RS256", headers={"kid": "test"})
            return self.auth.identify("Bearer " + token, self.origin)

        with patch.object(self.auth.keys, "fetch_data", return_value={"keys": [self.public]}):
            self.assertTrue(self.auth.has_signing_key())
            self.assertEqual(identify(), "user_Test")
            self.assertIsNone(identify(azp="https://other.example"))
            self.assertIsNone(identify(iss="https://other.example"))
            self.assertIsNone(identify(sts="pending"))
            self.assertIsNone(identify(exp=now - 60))
