"""Reuse validated, public build artifacts between production deployments."""
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parent
SHORT_HASH = re.compile(r"[0-9a-f]{32}\Z")
FULL_HASH = re.compile(r"[0-9a-f]{64}\Z")


def _file_digest(path):
    result = sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            result.update(chunk)
    return result.hexdigest()


def ranked_fingerprint(site):
    """Hash every staged input the ranked builder can read, plus its code/runtime."""
    digest = sha256(b"common-indices-ranked-cache-v2\0")
    node = subprocess.run(["node", "-p", "JSON.stringify(process.versions)"],
                          check=True, capture_output=True).stdout
    digest.update(node + b"\0")
    inputs = [("builder/" + name, ROOT / name) for name in ("build_ranked.cjs", "dataset_shards.js")]
    # The builder uses the first script reference of each type and the ordered
    # navigation queries. Other shell changes do not affect the snapshots.
    html = (site / "index.html").read_bytes()
    for kind in (b"search", b"preview", b"worker"):
        match = re.search(rb'data-' + kind + rb'="/([^"\n]+)"', html)
        if not match or not re.fullmatch(rb'records/ui/[^/]+\.js', match[1]):
            raise ValueError("Missing ranked-search input script")
        digest.update(kind + b"\0" + match[1] + b"\0")
    for query in re.findall(rb'data-query="([^"]+)"', html):
        digest.update(query + b"\0")
    inputs.extend((p.relative_to(site).as_posix(), p) for p in sorted((site / "records").rglob("*"))
                  if p.is_file())
    for name, path in inputs:
        if path.is_symlink():
            raise ValueError("Unexpected symlink in ranked-search input")
        digest.update(name.encode() + b"\0" + bytes.fromhex(_file_digest(path)))
    return digest.hexdigest()


def _ranked_keys(assets):
    if not isinstance(assets, dict) or set(assets) != {"outline", "manifest"}:
        raise ValueError("Invalid ranked-search manifest")
    manifest = assets["manifest"]
    if not isinstance(manifest, dict) or not {"india", "weather"}.issubset(manifest):
        raise ValueError("Missing common query snapshot")
    values = [assets["outline"], *manifest.values()]
    if not all(isinstance(v, str) and SHORT_HASH.fullmatch(v) for v in values):
        raise ValueError("Invalid ranked-search asset identifier")
    return sorted(set(values))


def _manifest_digest(assets):
    return sha256(json.dumps(assets, separators=(",", ":")).encode()).hexdigest()


def restore_ranked(site, cache_root, fingerprint):
    """Ignore missing or corrupt cache entries; never trust paths in the manifest."""
    entry = cache_root / fingerprint
    created = []
    try:
        data = json.loads((entry / "manifest.json").read_bytes())
        if not isinstance(data, dict) or data.get("fingerprint") != fingerprint:
            return None
        assets = data["assets"]
        keys = _ranked_keys(assets)
        if _manifest_digest(assets) != data.get("manifestSha256"):
            return None
        target = site / "records/start"
        for key in keys:
            source = entry / (key + ".bin")
            existing = target / (key + ".bin")
            if (source.is_symlink() or not source.is_file() or _file_digest(source)[:32] != key
                    or existing.is_symlink() or (existing.exists() and _file_digest(existing)[:32] != key)):
                return None
        target.mkdir(parents=True, exist_ok=True)
        for key in keys:
            existing = target / (key + ".bin")
            if not existing.exists():
                created.append(existing)
                shutil.copyfile(entry / (key + ".bin"), existing)
        return assets
    except (OSError, ValueError, KeyError, TypeError):
        for path in created:
            path.unlink(missing_ok=True)
        return None


def save_ranked(site, cache_root, fingerprint, assets):
    """Keep only one complete cache entry, after verifying content-addressed files."""
    if not FULL_HASH.fullmatch(fingerprint):
        raise ValueError("Invalid ranked-search fingerprint")
    keys = _ranked_keys(assets)
    cache_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".ranked-", dir=cache_root) as temp:
        staged = Path(temp) / "entry"
        staged.mkdir()
        for key in keys:
            source = site / "records/start" / (key + ".bin")
            if source.is_symlink() or _file_digest(source)[:32] != key:
                raise ValueError("Ranked-search output does not match its name")
            shutil.copyfile(source, staged / source.name)
        (staged / "manifest.json").write_text(json.dumps({
            "fingerprint": fingerprint, "assets": assets, "manifestSha256": _manifest_digest(assets)
        }))
        target = cache_root / fingerprint
        _replace_entry(staged, target)
    for candidate in cache_root.iterdir():
        if candidate != target and candidate.is_dir() and FULL_HASH.fullmatch(candidate.name):
            shutil.rmtree(candidate)


def save_guidance(site, cache_root):
    """Preserve the last complete public guidance tree for checksum-verified reuse."""
    cache_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".guidance-", dir=cache_root) as temp:
        staged = Path(temp) / "entry"
        (staged / "catalog").mkdir(parents=True)
        shutil.copyfile(site / "catalog/guidance.json", staged / "catalog/guidance.json")
        shutil.copytree(site / "catalog/guidance", staged / "catalog/guidance")
        _replace_entry(staged, cache_root / "current")


def _replace_entry(staged, target):
    previous = staged.parent / "previous"
    if target.exists():
        target.rename(previous)
    try:
        staged.rename(target)
    except OSError:
        if previous.exists():
            previous.rename(target)
        raise
