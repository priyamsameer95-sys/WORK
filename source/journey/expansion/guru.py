"""Read an APIs.guru v2/list.json snapshot and export service-level spec references.

Rebuild with python3 guru.py <snapshot>.  Metadata is from the selected OpenAPI
record, including its last catalog update. Service terms and authentication are
separate from OpenAPI document licenses. No requests to listed services are made.
"""
import collections
import gzip
import html
import json
import re
import sys
from pathlib import Path
from urllib.parse import quote, urlsplit

LIST = "https://api.apis.guru/v2/list.json"
BRANDS = {
    "apisetu.gov.in": "API Setu", "googleapis.com": "Google",
    "azure.com": "Microsoft Azure", "amazonaws.com": "Amazon Web Services",
    "github.com": "GitHub", "nexmo.com": "Vonage", "vonage.com": "Vonage",
    "vtex.local": "VTEX", "twilio.com": "Twilio", "nytimes.com": "The New York Times",
    "gov.bc.ca": "Government of British Columbia", "parliament.uk": "UK Parliament",
    "epa.gov": "US Environmental Protection Agency",
}
# Collapse versions, control/data planes and separate SDK clients for one service.
AWS = {part: line.split()[0] for line in """
amplify amplifybackend
apigateway apigatewaymanagementapi apigatewayv2
autoscaling autoscaling-plans
cloudhsmv2 cloudhsm
cloudsearch cloudsearchdomain
codestar codestar-connections codestar-notifications
cognito-idp cognito-identity cognito-sync
connect connect-contact-lens connectparticipant
dynamodb streams.dynamodb
ec2 ec2-instance-connect
ecr ecr-public
elasticloadbalancingv2 elasticloadbalancing
elasticmapreduce emr-containers
eventbridge events
finspace finspace-data
forecast forecastquery
greengrassv2 greengrass
iot iot-data iot-jobs-data
iot1click-devices iot1click-projects
iotevents iotevents-data
kinesisvideo kinesis-video-archived-media kinesis-video-media kinesis-video-signaling
kinesisanalyticsv2 kinesisanalytics
macie2 macie
mediapackage mediapackage-vod
mediastore mediastore-data
awsmigrationhub migrationhub-config
models.lex.v2 lex-models runtime.lex runtime.lex.v2
opsworks opsworkscm
personalize personalize-events personalize-runtime
pinpoint pinpoint-email
qldb qldb-session
rds rds-data
redshift redshift-data
route53 route53domains route53resolver
s3 s3control s3outposts
sagemaker runtime.sagemaker sagemaker-a2i-runtime sagemaker-edge sagemaker-featurestore-runtime
servicecatalog servicecatalog-appregistry
sesv2 email
ssm ssm-contacts ssm-incidents
sso sso-admin sso-oidc
timestream-query timestream-write
wafv2 waf waf-regional
workmail workmailmessageflow
""".splitlines() for part in line.split()}


def clean(s, limit=340):
    s = html.unescape(s or "")
    s = re.sub(r"(?is)<(?:style|script)\b.*?</(?:style|script)>|<[^>]+>", " ", s)
    s = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", s)
    s = re.sub(r"https?://\S+|[`*#]|[\x00-\x1f]", " ", s)
    s = " ".join(s.split()).strip(" |-")
    if len(s) <= limit:
        return s
    short = s[:limit].rsplit(" ", 1)[0]
    stop = short.rfind(". ")
    return short[:stop+1] if stop > 85 else short.rstrip(" ,:-") + "…"


def compact(s):
    return re.sub("[^a-z0-9]", "", s.casefold())


def group(domain, service, origin):
    if domain == "github.com":
        return "github.com"
    if domain == "azure.com":
        # A single Azure namespace can be distributed over dozens of specs.
        folder = re.search(r"/specification/([^/]+)/", origin, re.I)
        service = folder[1] if folder else service.split("-")[0]
    elif domain == "amazonaws.com":
        service = AWS.get(service, service)
    elif domain == "googleapis.com":
        service = {"adexchangebuyer2": "adexchangebuyer"}.get(service, service)
    elif domain in ("interzoid.com", "fungenerators.com"):
        service = ""
    elif domain == "nexmo.com":
        domain = "vonage.com"
    elif domain == "sportsdata.io":
        service = service.split("-")[0]
    elif domain == "amadeus.com":
        service = service.split("-")[1] if "-" in service else "flight"
    service = re.sub(r"[._-]v\d+(?:\.\d+)*$", "", service)
    service = re.sub("[^a-z0-9._-]+", "-", service.lower()).strip("-")
    return domain + (":" + service.casefold() if service else "")


def collect(data):
    candidates = []
    for key, record in data.items():
        domain, _, service = key.casefold().partition(":")
        if domain in {"testfire.net", "rudder.example.local", "netboxdemo.com", "ote-godaddy.com"}:
            continue
        preferred = record["versions"][record["preferred"]]
        info = preferred["info"]
        spec = quote(preferred["swaggerUrl"], safe=":/%+@._-")
        if not spec.startswith("https://api.apis.guru/v2/specs/"):
            continue
        origin = next((o["url"] for o in info.get("x-origin", [])
                       if o.get("url", "").startswith("https://")), "")
        family = group(domain, service, origin)
        name = clean(info["title"], 165)
        if not name or compact(name) in {"fastapi", "api", "apiv1", "swaggerpetstore", "apidocumentation"}:
            continue
        if "deprecated" in name.lower() or "(PII version)" in name:
            continue
        if domain == "azure.com" and " " not in name:
            name = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name)
        provider = BRANDS.get(domain, domain.removesuffix(".local"))
        categories = " ".join(info.get("x-apisguru-categories", [])).replace("_", " ")
        raw = info.get("description") or ""
        description = clean(raw)
        if description.startswith("Polls is a simple API"):
            continue
        if not description or description.casefold() == name.casefold():
            description = f"{provider} · {name}. See the OpenAPI specification for operations and schemas."
        base = re.search(r"(?i)\bbase url(?: for all api requests)? is\s+`?(https://[a-z0-9.-]+(?:/[a-z0-9._/-]*)?)(?=\s|`|$)", raw)
        url = base[1].rstrip(".") if base and "sandbox" not in base[1] else ""
        # This is the provider's schema if supplied. Never use it as a call target.
        docs = spec
        if origin and (urlsplit(origin).hostname or "").endswith("." + domain):
            docs = origin
        elif origin and urlsplit(origin).hostname == domain:
            docs = origin
        if domain == "github.com":
            docs = "https://docs.github.com/en/rest"
            url = "https://api.github.com"
        country = next((c for tld, c in [(".gov.in", "India"), (".gov.bc.ca", "Canada"),
                         (".gov.uk", "United Kingdom"), (".parliament.uk", "United Kingdom"),
                         (".gov", "United States")] if ("." + domain).endswith(tld)), "")
        if domain in {"nasa.gov", "ornl.gov"}:
            country = ""
        row = dict(id="guru:"+family, name=name, provider=provider, docs=docs,
                   url=url, spec=spec, description=description, country=country,
                   topic=categories, auth="", license="", source=quote(preferred.get("link") or LIST, safe=":/%+@._-"),
                   updated=preferred["updated"][:10], method="", inputs="", outputs="")
        if domain == "github.com" and key != "github.com:api.github.com":
            continue
        rank = (domain == "amazonaws.com" and service == AWS.get(service),
                "preview" not in origin.casefold(), bool(raw), preferred["updated"], -len(key))
        candidates.append((rank, key, row, origin))
    seen = set()
    for _, key, row, origin in sorted(candidates, reverse=True):
        name = re.sub(r"(?i)\bv(?:ersion\s*)?\d+([.]\d+)*\b", "", row["name"])
        identities = {row["id"], row["spec"], row["docs"], (row["provider"], compact(name))}
        if origin:
            identities.add(origin)
        if identities.isdisjoint(seen):
            yield row
        seen.update(identities)


if __name__ == "__main__":
    data = json.loads(Path(sys.argv[1]).read_bytes())
    rows = sorted(collect(data), key=lambda r: r["id"])
    out = Path(__file__).with_suffix(".jsonl.gz")
    with gzip.GzipFile(str(out), "wb", mtime=0) as f:
        for row in rows:
            assert all(isinstance(value, str) for value in row.values())
            f.write((json.dumps(row, ensure_ascii=False) + "\n").encode())
    print(len(data), "source records,", len(rows), "distinct services")
    print(collections.Counter(row["provider"] for row in rows).most_common(10))
