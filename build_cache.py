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
    digest = sha256(b"common-indices-ranked-cache-v1\0")
    node = subprocess.run(["node", "--version"], check=True, capture_output=True).stdout
    digest.update(node + b"\0")
    inputs = [("builder/" + name, ROOT / name) for name in ("build_ranked.cjs", "dataset_shards.js")]
    inputs.append(("index.html", site / "index.html"))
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
    if not isinstance(manifest, dict) or not manifest:
        raise ValueError("Empty ranked-search manifest")
    values = [assets["outline"], *manifest.values()]
    if not all(isinstance(v, str) and SHORT_HASH.fullmatch(v) for v in values):
        raise ValueError("Invalid ranked-search asset identifier")
    return sorted(set(values))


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
        target = site / "records/start"
        for key in keys:
            source = entry / (key + ".bin")
            existing = target / (key + ".bin")
            if (source.is_symlink() or not source.is_file() or _file_digest(source)[:32] != key
                    or (existing.exists() and (existing.is_symlink() or _file_digest(existing)[:32] != key))):
                return None
        target.mkdir(parents=True, exist_ok=True)
        for key in keys:
            existing = target / (key + ".bin")
            if not existing.exists():
                shutil.copyfile(entry / (key + ".bin"), existing)
                created.append(existing)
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
        (staged / "manifest.json").write_text(json.dumps({"fingerprint": fingerprint, "assets": assets}))
        target = cache_root / fingerprint
        if target.exists():
            shutil.rmtree(target)
        staged.rename(target)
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
        target = cache_root / "current"
        if target.exists():
            shutil.rmtree(target)
        staged.rename(target)
