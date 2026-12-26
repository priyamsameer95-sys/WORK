"""Static release for Vercel. Publish the interactive client, catalog metadata and public source guides."""
import hashlib
import json
import base64
import gzip
import shutil
from tempfile import TemporaryDirectory
from pathlib import Path

import serve
import discovery
from catalog_pack_build import build_pack
from discovery_pages import home

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "dist"
RUNTIME = ROOT / "catalog_runtime"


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
    datasets = ROOT/"datasets.js"
    dataset_version = hashlib.sha256(datasets.read_bytes()).hexdigest()
    refs["extendedDatasets"] = f"/records/{dataset_version}.js"
    refs["extendedDatasetPrefix"] = "/records/"
    yield refs["extendedDatasets"].lstrip("/"),datasets
    checksums = json.loads((ROOT/"expansion.json").read_bytes())["checksums"]
    page = 0
    with datasets.open("rb") as stream:
        for line in stream:
            if not line.startswith(b'"'):
                continue
            content = line.strip()[1:-2]
            if page>=len(checksums) or hashlib.sha256(content).hexdigest()!=checksums[page]:
                raise ValueError("Dataset detail shard does not match the manifest")
            yield f"records/{checksums[page]}.txt",content
            page+=1
    if page!=len(checksums):
        raise ValueError("Incomplete dataset detail shards")
    packed["files"] = refs
    shell = shell.replace("@@PACK@@", json.dumps(packed, separators=(",", ":")).replace("<", "\\u003c"))
    shell = shell.replace('<html lang="en">', '<html lang="en" data-hosted>', 1)
    assert 'data-hosted' in shell
    shell = home(shell)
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
        if name == "preview.css":
            yield name,(ROOT/name).read_bytes()+b"""
.home-footer .directory-link{display:inline-flex;align-items:center;min-height:44px;color:inherit;text-decoration:none}
@media(max-width:420px){.home-footer nav{gap:12px;font-size:13px}}
"""
        else:
            yield name, ROOT/name
    for image in (ROOT/'source/journey/artwork_samples').glob('monet-*.jpg'):
        yield 'illustrations/'+image.name, image
    for font in (ROOT/"fonts").glob("*"):
        if font.suffix in (".woff2", ".txt"):
            yield "fonts/"+font.name, font
    catalog = json.loads((ROOT/"pilot-catalog.v1.json").read_bytes())
    attribution = gzip.decompress(base64.b64decode(packed["license"]))
    yield from discovery.generate(catalog, attribution, serve)


def write_site():
    # Build both outputs before swapping either one into place.
    with TemporaryDirectory(prefix=".ci-build-", dir=ROOT) as work:
        work = Path(work)
        fresh, fresh_runtime = work / "dist", work / "catalog_runtime"
        old, old_runtime = work / "previous-dist", work / "previous-runtime"
        for name, source in compile_site():
            target = fresh / name
            target.parent.mkdir(exist_ok=True, parents=True)
            if isinstance(source, Path):
                shutil.copyfile(source, target)
            else:
                target.write_bytes(source)
        build_pack(fresh, fresh_runtime / "catalog.pack")
        had_dist, had_runtime = OUT.exists(), RUNTIME.exists()
        new_dist = new_runtime = False
        try:
            if had_dist:
                OUT.rename(old)
            if had_runtime:
                RUNTIME.rename(old_runtime)
            fresh_runtime.rename(RUNTIME)
            new_runtime = True
            fresh.rename(OUT)
            new_dist = True
        except BaseException:
            if new_dist:
                OUT.rename(fresh)
            if new_runtime:
                RUNTIME.rename(fresh_runtime)
            if had_dist and old.exists():
                old.rename(OUT)
            if had_runtime and old_runtime.exists():
                old_runtime.rename(RUNTIME)
            raise
    print("Published the interactive edition and private catalog")


if __name__=="__main__":
    write_site()
