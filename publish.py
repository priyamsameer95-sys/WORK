"""Static release for Vercel. Only the interactive client and reviewed records ship."""
import hashlib
import json
import re
import shutil
from pathlib import Path

import serve

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "dist"


def compile_site():
    shell = (ROOT / "index.html").read_text()
    packed = json.loads(serve.render_page(b"@@PACK@@"))
    assert all(name in packed for name in ("head", "services", "engine", "datasets", "cats"))
    assert "data-home-panel" in shell and "topicVignette" in shell
    assert shell.count("@@PACK@@") == 1
    # Retain a small synchronous search index. Fetch service/dataset details
    # only when requested. Content names keep older tabs from mixing versions.
    refs = {}
    for key in list(packed):
        if key in ("engine", "head", "services", "cats", "license"):
            continue
        raw = packed.pop(key).encode("ascii")
        path = "records/" + hashlib.sha256(raw).hexdigest() + ".txt"
        refs[key] = "/" + path
        yield path, raw
    packed["files"] = refs
    shell = shell.replace("@@PACK@@", json.dumps(packed, separators=(",", ":")).replace("<", "\\u003c"))
    shell = shell.replace('<html lang="en">', '<html lang="en" data-hosted>', 1)
    assert 'data-hosted' in shell
    shell = shell.replace("</head>", '<meta name="description" content="Search public APIs and datasets by topic, place or provider. Compare access, explore examples and try requests.">\n</head>')
    # Make the static HTML visible before the catalog scripts finish loading.
    prefix, code = shell.split('<script id="packed" type="application/json">', 1)
    data, remainder = code.split("</script>", 1)
    client, end = remainder.split('<script>', 1)[1].rsplit('</script>', 1)
    assert "const packed = JSON.parse(document.getElementById('packed').textContent);" in client
    client = client.replace("JSON.parse(document.getElementById('packed').textContent)", data, 1)
    client = client.replace("document.getElementById('packed').remove();", "", 1)
    runtime = (ROOT/"preview.js").read_bytes()
    assert b'hostedRead' in runtime
    for name, body in (("preview",runtime), ("search",client.encode())):
        asset = name + "-" + hashlib.sha256(body).hexdigest()[:16] + ".js"
        yield asset, body
        prefix += '<script defer src="/' + asset + '"></script>\n'
    yield "index.html", (prefix+end).encode()
    # Search Console checks this exact root URL on subsequent deployments.
    verification = ROOT / "googleb8eb0fb552c3fe7f.html"
    yield verification.name, verification
    for name in ("preview.css", "artwork.css", "datasets.js"):
        yield name, ROOT/name
    for font in (ROOT/"fonts").glob("*"):
        if font.suffix in (".woff2", ".txt"):
            yield "fonts/"+font.name, font
    # Materialize read-only guide pages. No public relay, handlers, or arbitrary URLs.
    catalog = json.loads((ROOT/"pilot-catalog.v1.json").read_bytes())
    for key, record in catalog["items"].items():
        assert re.fullmatch(r"[A-Za-z0-9_:-]+",key)
        yield "guide/"+key+".html",serve.pilot_html(record)
        yield "metadata/"+key+".json",json.dumps(record,ensure_ascii=False).encode()
    yield "metadata/index.json",json.dumps(catalog,ensure_ascii=False).encode()
    directory = serve.guide_directory(catalog, "").decode()
    directory = re.sub(r'<form role="search".*?</form>', '<a href="/">Search the full index</a>', directory, flags=re.S)
    yield "guide/index.html", directory.encode()


def write_site():
    for name, source in compile_site():
        target=OUT/name
        target.parent.mkdir(exist_ok=True,parents=True)
        if isinstance(source,Path):
            shutil.copyfile(source,target)
        else:
            target.write_bytes(source)
    print("Published the interactive edition to dist")


if __name__=="__main__":
    write_site()
