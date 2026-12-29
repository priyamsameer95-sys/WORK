"""Verify the short-lived BotID verdict from the same-origin Node endpoint."""
from hashlib import sha256
import hmac
import json
import re
from time import time


def valid_proof(secret, proof, origin, authorization, form):
    if not re.fullmatch(r"[a-f0-9]{64}", secret) or not re.fullmatch(r"[0-9]{1,12}\.[a-f0-9]{64}", proof):
        return False
    expiry, signature = proof.split(".", 1)
    now = int(time())
    if not now <= int(expiry) <= now + 65:
        return False
    payload = json.dumps([
        "ci-contribution-botid-v1", int(expiry), origin,
        sha256(authorization.encode()).hexdigest(), sha256(form).hexdigest(),
    ], separators=(",", ":")).encode()
    expected = hmac.new(bytes.fromhex(secret), payload, sha256).hexdigest()
    return hmac.compare_digest(expected, signature)
