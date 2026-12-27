"""Validation for public listings and reports. Submitted links are never fetched."""
import ipaddress
import re
import unicodedata
from urllib.parse import unquote, urlsplit

TERMS_VERSION = '2026-12-28-IN-1'
ACCESS = ('Open access', 'Free registration', 'API key', 'OAuth', 'Restricted', 'Paid', 'Other', 'Unknown')
METHODS = ('GET', 'POST', 'PUT', 'PATCH', 'DELETE')
LIMITS = dict(role=11, display=80, name=140, provider=140, url=1500, description=1200,
              kind=7, access=20, build=800, method=6, endpoint=1500, notes=800, identifier=160)
SUBMISSION_FIELDS = set(LIMITS) | {'terms', 'authority', 'contactMode', 'contactConsent',
                                   'contactAddress', 'edit', 'revision'}

# These are guardrails against accidental disclosure, not a way to certify a listing.
PRIVATE = re.compile(
    r'(?:[^\s/@]+@[^\s/@]+\.[^\s/@]+|'
    r'\bbearer\s+[\w.+=/-]+|-----BEGIN [^\n]*PRIVATE KEY|'
    r'\b(?:gh[pousr]_|github_pat_|sk[-_]|AKIA|AIza)[\w-]{12,}|'
    r'\beyJ[\w-]+\.[\w-]+\.[\w-]+|'
    r'(?<![a-z0-9])(?:key|api[-_ ]?key|api[-_ ]?token|access[-_ ]?token|id[-_ ]?token|'
    r'refresh[-_ ]?token|token|auth|authorization|password|passwd|secret|client[-_ ]?secret|'
    r'(?:x-amz-|x-goog-)?(?:credential|signature)|sig|session(?:id)?)[\s"\']*[:=]\s*\S)',
    re.I)
UNSAFE = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069]')
DOMAIN_LABEL = re.compile(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?')


def decoded(value):
    for _ in range(3):
        value = unquote(value)
    return unicodedata.normalize('NFKC', value)


def sensitive(value):
    text = decoded(value)
    return PRIVATE.search(text) or UNSAFE.search(text)


def valid_link(value, endpoint=False):
    if not value or len(value) > LIMITS['url'] or sensitive(value):
        return False
    if re.search(r'[\s<>"\\]', value) or '\\' in decoded(value):
        return False
    try:
        link = urlsplit(value)
        if link.scheme not in (('https',) if endpoint else ('http', 'https')):
            return False
        if not link.hostname or link.username is not None or link.port == 0 or '%' in link.netloc:
            return False
        host = link.hostname.encode('idna').decode('ascii').rstrip('.')
        try:
            ip = ipaddress.ip_address(host)
        except ValueError:
            labels = host.split('.')
            # Disallow alternative numeric encodings of IP literals accepted by browsers.
            return (len(labels) > 1 and len(host) <= 253
                    and not re.fullmatch(r'(?:0x[a-f0-9]*|\d+)', labels[-1])
                    and labels[-1] not in ('local', 'localhost', 'internal', 'lan', 'home')
                    and all(DOMAIN_LABEL.fullmatch(s) for s in labels))
        return ip.is_global and not ip.is_multicast and not ip.is_reserved
    except ValueError:
        return False


def validate_source(data):
    if data.get('kind') not in ('API', 'Dataset'):
        return 'Choose API or dataset.'
    if not valid_link(data.get('url', '')):
        return 'Use a public HTTP or HTTPS documentation link without credentials or email addresses.'


def validate(data, email):
    if data.keys() - SUBMISSION_FIELDS:
        return 'Unexpected field. Reload the form and try again.'
    if data.get('terms') != TERMS_VERSION or data.get('authority') != 'yes':
        return 'Accept the current contributor terms and confirm your authority to publish.'
    if data.get('role') not in ('creator', 'recommender') or data.get('access') not in ACCESS:
        return 'Choose your connection to the resource and how to access it.'
    error = validate_source(data)
    if error:
        return error
    if not data.get('name') or not data.get('provider'):
        return 'Enter the resource name and provider.'
    if any(len(data.get(k, '')) > n for k, n in LIMITS.items()):
        return 'One or more fields exceed their length limit.'
    if any(sensitive(data.get(k, '')) for k in LIMITS):
        return 'Remove email addresses, credentials or hidden characters from listing fields.'
    if any(len(data.get(k, '')) < 10 for k in ('description', 'build')):
        return 'Describe a use case and what someone could build in at least 10 characters each.'
    if data['kind'] == 'API':
        if data.get('identifier'):
            return 'Use the dataset identifier only for datasets.'
        endpoint, method = data.get('endpoint'), data.get('method')
        if endpoint or data['role'] == 'creator':
            if not valid_link(endpoint, endpoint=True) or method not in METHODS:
                return 'Enter a public HTTPS endpoint without secrets and choose an HTTP method.'
        elif method and method not in METHODS:
            return 'Choose an HTTP method.'
    elif data.get('endpoint') or data.get('method'):
        return 'Only APIs have an endpoint and HTTP method.'

    mode = data.get('contactMode')
    if mode == 'none':
        if data.get('contactAddress') or data.get('contactConsent'):
            return 'Clear the contact details or explicitly choose to share them.'
    elif mode == 'verified' and data['role'] == 'creator':
        if not email or data.get('contactAddress') != email or data.get('contactConsent') != 'yes':
            return 'Confirm the contact address shown in the preview or publish without email.'
    else:
        return 'Only creators can choose a public contact address.'


def valid_email(value):
    return (isinstance(value, str) and len(value) <= 254 and bool(re.fullmatch(
        r"[A-Za-z0-9_%+.-]{1,64}@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+", value)))
