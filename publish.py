"""Static release for Vercel. Publish the interactive client, catalog metadata and public source guides."""
import hashlib
import json
import base64
import gzip
import shutil
import os
import subprocess
from tempfile import TemporaryDirectory
from pathlib import Path

import serve
import discovery
from ci_analytics import instrument
from platform_edition import render_platform
from home_edition import publish_home_edition
from catalog_pack_build import build_pack
from catalog_records import Catalog, browse_page, part_asset
from discovery_pages import home
from hosted_search import build_index, detail_blocks, hosted_client
from first_search import inline, split_client

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "dist"
RUNTIME = ROOT / "catalog_runtime"


def ui_path(name, body, suffix):
    # /records/ has immutable browser caching. Never put an unversioned file there.
    return f'records/ui/{name}-{hashlib.sha256(body).hexdigest()[:20]}.{suffix}'


def shared_fonts(style):
    """Reuse the homepage's immutable fonts on other public routes."""
    for font in (ROOT/"fonts").glob("*.woff2"):
        path = ui_path(font.stem, font.read_bytes(), "woff2")
        style = style.replace("/fonts/" + font.name, "/" + path)
    return style.encode()


def publish_home(prefix, end, runtime, client, worker=None, critical=None):
    scripts = {}
    for name, body in (("preview", runtime), ("search", client)):
        path = ui_path(name, body, "js")
        scripts[name] = "/" + path
        yield path, body
    css = (ROOT/"preview.css").read_text() + """
.home-footer .directory-link{display:inline-flex;align-items:center;justify-content:center;min-height:44px;color:inherit;text-decoration:none}
.home-footer nav{flex-wrap:wrap;justify-content:center;max-width:100%;row-gap:0}
#searchBoot{text-align:center;font:400 14px/1.5 var(--ci-body);margin:10px auto 0}
@media(max-width:1000px){.home-footer{flex-direction:column;justify-content:center;gap:0;padding-block:4px}}
@media(max-width:560px){
 .home-footer nav{display:grid;grid-template-columns:auto auto auto;gap:0 14px;font-size:13px}
 .home-footer nav button{justify-self:center}
}
@media(max-width:360px){.home-footer nav{gap:0 7px;font-size:12px}#homeIntro{flex-wrap:wrap;justify-content:center}}
"""
    fonts = {}
    for font in sorted((ROOT/"fonts").glob("*.woff2")):
        body = font.read_bytes()
        path = ui_path(font.stem, body, "woff2")
        yield path, body
        fonts[font.stem] = "/" + path
        css = css.replace(f'url("fonts/{font.name}")', f'url("/{path}")')
    if 'url("fonts/' in css:
        raise ValueError("Unresolved relative font in hosted stylesheet")
    style = css.encode()
    stylesheet = ui_path("preview", style, "css")
    yield stylesheet, style
    preload = ''.join(f'<link rel="preload" as="font" type="font/woff2" crossorigin href="{fonts[key]}">'
                      for key in ("inter", "space-grotesk"))
    original = '<link rel="stylesheet" href="/preview.css">'
    assert prefix.count(original) == 1
    boot = (ROOT/"home_boot.js").read_text()
    attr = f' data-worker="/{worker}"' if worker else ""
    early = ""
    if critical:
        # Start the public dataset worker in parallel with CSS for search links.
        entry = boot.index("// Keep plain visits light.")
        worker_boot, boot = boot[:entry], boot[entry:]
        assets = {**critical, "scripts": list(scripts.values())}
        first = (ROOT/"first_load.js").read_text().replace("__START_FILES__", inline(assets))
        assert "</script" not in (worker_boot + first).lower()
        early = f'<script{attr}>' + worker_boot + first + '</script>'
        # The idle homepage only shows one slash. Save JetBrains for code.
        early += '<style>.field-key{font-family:ui-monospace,monospace}</style>'
        attr = ""
    prefix = prefix.replace(original, preload + early + f'<link rel="stylesheet" href="/{stylesheet}">')
    prefix = prefix.replace('<div id="announce"', '<p id="searchBoot" role="status" hidden></p><div id="announce"', 1)
    assert "</script" not in boot.lower() and 'id="searchBoot"' in prefix
    script = f'<script data-preview="{scripts["preview"]}" data-search="{scripts["search"]}"{attr}>{boot}</script>'
    nav = '<nav aria-label="About Common Indices">'
    prefix = prefix.replace(nav, nav + '<a class="directory-link" href="/agents">For agents</a>', 1)
    yield "index.html", (prefix + script + end).encode()


def with_browse_entries(files):
    # The three entry pages need only the first feed shard of each kind.
    required = {"catalog/index.json", part_asset("api", 1), part_asset("dataset", 1)}
    entries = {}
    for name, body in files:
        if name in required:
            entries[name] = body
        yield name, body
    catalog = Catalog(entries.__getitem__)
    for kind in (None, "api", "dataset"):
        body = browse_page(catalog, kind)
        if not body:
            raise ValueError("Missing catalog entry page")
        yield f"catalog-entry/{kind or 'index'}.html", body


def compile_site():
    shell = (ROOT / "index.html").read_text()
    packed = json.loads(serve.render_page(b"@@PACK@@"))
    assert all(name in packed for name in ("head", "services", "engine", "datasets", "cats"))
    assert "data-home-panel" in shell and "topicVignette" in shell
    assert shell.count("@@PACK@@") == 1
    # Retain a small synchronous search index. Fetch service/dataset details
    # only when requested. Content names keep older tabs from mixing versions.
    refs = {}
    core = packed["datasets"].encode("ascii")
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
    # Keep all former script URLs available, including the predecessor used by
    # release_assets to rebuild older editions. Only new visits get this worker.
    legacy = client.encode()
    yield ui_path("search", legacy, "js"), legacy
    worker = yield from build_index(core, datasets, client)
    worker_path = ui_path("datasets", worker, "js")
    yield worker_path, worker
    expected = json.loads((ROOT/"expansion.json").read_bytes())["stats"]["added"]["datasets"]
    details = yield from detail_blocks(datasets, expected)
    previous = hosted_client(client, details)
    yield ui_path("preview", runtime, "js"), runtime
    yield ui_path("search", previous, "js"), previous
    runtime, current, critical = yield from split_client(runtime, previous)
    yield from publish_home(prefix, end, runtime, current, worker_path, critical)
    # Search Console checks this exact root URL on subsequent deployments.
    verification = ROOT / "googleb8eb0fb552c3fe7f.html"
    yield verification.name, verification
    yield "ci-analytics.js", ROOT / "ci-analytics.js"
    yield from edition_assets()
    for name in ("index.html", "catalog.js", "openapi.json", "quickstart.py", "n8n-fact-checker.json"):
        yield "agents/" + name, ROOT / "agents" / name
    for name in ("preview.css", "artwork.css", "datasets.js"):
        yield name, ROOT/name
    for image in (ROOT/'source/journey/artwork_samples').glob('monet-*.jpg'):
        yield 'illustrations/'+image.name, image
    for font in (ROOT/"fonts").glob("*"):
        if font.suffix in (".woff2", ".txt"):
            yield "fonts/"+font.name, font
    for asset in ("style.css", "auth.js", "client.js"):
        yield "contribute/"+asset, ROOT/"contributions"/asset
    if os.getenv("VERCEL_ENV") in ("preview", "production") and os.getenv("CI_CONTRIBUTOR_BOTID_SECRET"):
        bundle = subprocess.run([
            str(ROOT / "node_modules/.bin/esbuild"), "contributions/botid-client.mjs",
            "--bundle", "--minify", "--format=esm", '--define:process.env.NODE_ENV="production"',
        ], cwd=ROOT, check=True, stdout=subprocess.PIPE).stdout
        yield "contribute/botid-client.js", bundle
        if os.getenv("VERCEL_ENV") == "preview":
            for asset in ("botid-preview.html", "botid-preview.js"):
                yield "contribute/" + asset, ROOT / "contributions" / asset
    for asset in ("design.css","live.js","signin.js"):
        yield "contribute/cases/"+asset, ROOT/"contributions"/"cases"/asset
    catalog = json.loads((ROOT/"pilot-catalog.v1.json").read_bytes())
    attribution = gzip.decompress(base64.b64decode(packed["license"]))
    yield from with_browse_entries(discovery.generate(catalog, attribution, serve))


def edition_assets():
    """Publish only the public presentation files and known topic artwork."""
    for name in ("platform.css", "ai_setup.css", "ai_setup.js", "sector-results.css",
                 "results-ux.css", "sector-art.js", "home-hints.js", "home-footer-v2.css",
                 "record-edition.css", "autocomplete.json", "about.html"):
        yield name, ROOT / name
    for prefix, extension, count in (("CI-", "png", 46), ("s", "jpg", 13)):
        for number in range(1, count + 1):
            stem = f"{number:02}" if prefix == "CI-" else str(number)
            name = f"sector-art/{prefix}{stem}.{extension}"
            yield name, ROOT / name


def write_site():
    # Build both outputs before swapping either one into place.
    with TemporaryDirectory(prefix=".ci-build-", dir=ROOT) as temp_dir:
        work = Path(temp_dir)
        fresh, fresh_runtime = work / "dist", work / "catalog_runtime"
        old, old_runtime = work / "previous-dist", work / "previous-runtime"
        production = os.getenv("VERCEL_ENV") == "production"
        cache = ROOT / ".vercel/cache"
        for name, source in compile_site():
            target = fresh / name
            target.parent.mkdir(exist_ok=True, parents=True)
            if name in {"directory.css", "contribute/style.css"}:
                source = shared_fonts(source.read_text())
            if name.endswith(".html") and name != "googleb8eb0fb552c3fe7f.html":
                source = instrument(source.read_bytes() if isinstance(source, Path) else source)
                source = render_platform(name, source)
            if isinstance(source, Path):
                shutil.copyfile(source, target)
            else:
                target.write_bytes(source)
        if (fresh/"index.html").is_file():
            from hosted_delivery import publish_delivery
            from ranked_search import publish_ranked
            publish_ranked(fresh, cache=cache / "ranked-search" if production else None)
            publish_delivery(fresh)
        build_pack(fresh, fresh_runtime / "catalog.pack", block_rows=128, block_codec="gzip")
        if (fresh/"catalog/index.json").is_file():
            from catalog_records import build_related
            from catalog_facts import build_reviewed
            build_related(fresh, fresh_runtime)
            build_reviewed(fresh_runtime)
            from release_assets import restore_assets, verify_discovery_files
            from sitemap_dates import apply_lastmod
            from scale_pipeline import MANIFEST, STATE, build
            from sitemap_dates import LEDGER
            history = ROOT / ".vercel/cache/catalog-history"
            previous = RUNTIME
            if production and not (RUNTIME / STATE).exists() and all(
                    (history / name).is_file() for name in (STATE, LEDGER)):
                previous = history
            guidance = OUT
            if production and not (OUT / MANIFEST).is_file():
                guidance = cache / "catalog-guidance/current"
            build(fresh, fresh_runtime, guidance, previous)
            apply_lastmod(fresh, fresh_runtime, previous)
            verify_discovery_files(fresh)
            restore_assets(fresh)
            from publish_listings import publish_listings
            publish_listings(fresh)
            publish_home_edition(fresh)
            from verify_agents import verify
            verify(fresh_runtime / "catalog.pack")
            # Vercel persists the build cache only on successful deployments.
            # Never mix preview revisions into the production history.
            if production:
                history.mkdir(parents=True, exist_ok=True)
                for name in (STATE, LEDGER):
                    shutil.copy2(fresh_runtime / name, history / name)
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
        if production and (OUT / "catalog/guidance.json").is_file():
            from build_cache import save_guidance
            try:
                save_guidance(OUT, cache / "catalog-guidance")
            except (OSError, ValueError) as exc:
                print("Guidance cache could not be saved:", exc, flush=True)
    print("Published the interactive edition and private catalog")


if __name__=="__main__":
    if os.getenv("VERCEL") == "1" or os.getenv("BUILD_ATLAS") == "1":
        import sys
        # Fail fast on unavailable dependencies before rebuilding a million listings.
        python = ROOT / ".venv/bin/python"
        command = [str(python) if python.is_file() else sys.executable, "-B", "-u", "build_atlas.py"]
        with TemporaryDirectory(prefix="atlas-models-") as models:
            subprocess.run([*command, "--prepare", models], cwd=ROOT, check=True)
            write_site()
            subprocess.run([*command, "--build", models], cwd=ROOT, check=True)
    else:
        write_site()
