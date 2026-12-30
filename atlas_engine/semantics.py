"""Optional local multilingual nearest-neighbor search for Common Indices.

The index is a proposal source. Its output is never evidence of eligibility.
No model or network service is contacted by the serving or build path.
"""

import argparse
from functools import cached_property, lru_cache
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import tempfile
import time
from .storage import DATA, ROOT, Catalog

try:
    import numpy as np
    from tokenizers import Tokenizer
except (ImportError, OSError):
    np = Tokenizer = None
try:
    import simsimd
except (ImportError, OSError):
    simsimd = None

MODEL = "minishlab/potion-multilingual-128M"
REVISION = "73908c3438cf03b6a01bcb9611d62b23d0726f08"
FILES = {
    "config.json": "595e4cab2093732efd5dbe084fd5c1826b5eea693b73b4c1fd971672867d2e54",
    "model.safetensors": "14b5eb39cb4ce5666da8ad1f3dc6be4346e9b2d601c073302fa0a31bf7943397",
    "tokenizer.json": "19f1909063da3cfe3bd83a782381f040dccea475f4816de11116444a73e1b6a1",
}
SCHEMA = 1
DIM, TOKENS = 256, 500353
HOME = DATA / "semantic"
RNG = 376201


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def download(home=HOME):
    """Explicit opt-in download of immutable data files. Never run on a search."""
    from urllib.request import urlopen
    import shutil

    model = home / "model"
    model.mkdir(exist_ok=True, parents=True)
    for name, sha in FILES.items():
        path = model / name
        if path.is_file() and digest(path) == sha:
            continue
        with tempfile.TemporaryDirectory(dir=home) as td:
            temp = Path(td) / name
            with urlopen(
                f"https://huggingface.co/{MODEL}/resolve/{REVISION}/{name}", timeout=90
            ) as src:
                with temp.open("wb") as dest:
                    shutil.copyfileobj(src, dest)
            if digest(temp) != sha:
                raise OSError(f"Unexpected model digest for {name}")
            os.replace(temp, path)


def normalize(matrix):
    return matrix / np.maximum(np.linalg.norm(matrix, axis=1, keepdims=True), 1e-12)


def quantize(matrix):
    scale = 127 / np.maximum(np.abs(matrix).max(axis=-1, keepdims=True), 1e-12)
    return np.rint(matrix * scale).astype(np.int8)


class Encoder:
    def __init__(self, folder, query_index=None):
        if np is None:
            raise ImportError("Install requirements-semantic.txt to enable semantic search.")
        # Full digests are checked by the release build. Avoid scanning the
        # entire memory-mapped model on a cold serverless request.
        if not (DATA / "atlas-ready.json").exists():
            for fname, sha in FILES.items():
                if digest(folder / fname) != sha:
                    raise ValueError("Multilingual encoder checksum mismatch.")
        self.folder = folder
        self.query_tokenizer = None
        if query_index is not None:
            from fast_atlas import QueryTokenizer
            self.query_tokenizer = QueryTokenizer(query_index)
        # Map this exact pinned, single-tensor artifact read-only. Avoid a 512 MB
        # process-local copy from eager tensor loading. Never deserialize Python code.
        path = folder / "model.safetensors"
        with path.open("rb") as fh:
            offset = struct.unpack("<Q", fh.read(8))[0]
            tensor = json.loads(fh.read(offset))["embeddings"]
        size = TOKENS * DIM * 4
        if (
            tensor != dict(dtype="F32", shape=[TOKENS, DIM], data_offsets=[0, size])
            or path.stat().st_size != offset + 8 + size
        ):
            raise ValueError("Unexpected multilingual encoder shape.")
        self.weights = np.memmap(
            path, dtype="<f4", mode="r", offset=offset + 8, shape=(TOKENS, DIM)
        )

    @cached_property
    def tokenizer(self):
        # Offline embedding batches and older snapshots still use the full
        # native model. New query workers don't need to compile it.
        tok = Tokenizer.from_file(str(self.folder / "tokenizer.json"))
        return tok.compile() if hasattr(tok, "compile") else tok

    def query(self, text):
        if self.query_tokenizer is not None:
            ids = self.query_tokenizer.ids(text)
        else:
            ids = [i for i in self.tokenizer.encode(text, add_special_tokens=False).ids if i > 1]
        if not ids:
            return None
        vec = self.weights[ids].sum(axis=0)
        return quantize(vec) if vec.any() else None

    def batch(self, texts):
        chunks = self.tokenizer.encode_batch(texts, add_special_tokens=False)
        rows = [[i for i in c.ids if i > 1] or [0] for c in chunks]
        # 0 is the encoder's all-zero pad row. Sum and mean have the same
        # direction after L2 normalization. Empty fields contribute zero.
        starts = np.cumsum([0] + [len(row) for row in rows[:-1]])
        flat = np.fromiter((i for row in rows for i in row), np.int32)
        return normalize(np.add.reduceat(self.weights[flat], starts, axis=0))

    def documents(self, records):
        """Embed titles plus independently weighted source context and capability."""
        titles, context, extra, extra_ids, extra_weights = [], [], [], [], []
        for i, r in enumerate(records):
            api = r["kind"] == "api"
            title = re.sub(r"[-_]+", " ", r.get("title") or "")[:500]
            titles.append(title)
            country = r.get("country") or ""
            provider = r.get("provider") or ""
            if r.get("catalog") == "Hugging Face":
                provider = r.get("task") or ""
            context.append(
                " ".join([str(provider)[:140], country if country != "Global" else ""]).strip()
            )
            desc = r.get("description") or r.get("summary")
            if desc:
                extra.append(str(desc)[:420])
                extra_ids.append(i)
                extra_weights.append(1.1 if api else 0.35)
        matrix = self.batch(titles) + 0.24 * self.batch(context)
        if extra:
            matrix[extra_ids] += self.batch(extra) * np.asarray(extra_weights, np.float32)[:, None]
        return quantize(matrix)


@lru_cache(maxsize=1)
def encoder(folder, query_index=None):
    return Encoder(folder, query_index)


def assign(rows, centers):
    # Cosine argmax is scale invariant for a given nonzero row.
    return (rows.astype(np.float32) @ centers.T).argmax(axis=1)


def train(vectors, rng):
    n = len(vectors)
    size = min(49152, n)
    sample = normalize(vectors[rng.choice(n, size, replace=False)].astype(np.float32))
    k = min(1024, max(1, size // 24))
    centers = sample[rng.choice(size, k, replace=False)].copy()
    for _ in range(7):
        groups = np.concatenate(
            [assign(sample[i : i + 3072], centers) for i in range(0, size, 3072)]
        )
        # Keep singleton or unpopulated clusters stable without iterative online state.
        order = np.argsort(groups, kind="stable")
        active, starts = np.unique(groups[order], return_index=True)
        centers[active] = normalize(np.add.reduceat(sample[order], starts, axis=0))
    return centers


def build(catalog, home=HOME):
    import fast_atlas
    start = time.perf_counter()
    model = encoder(home / "model")
    count, apis = catalog.total, catalog.counts["apis"]
    batch = 1536
    rng = np.random.default_rng(RNG)
    # Publish by replacing a small pointer only once every file checks out.
    with tempfile.TemporaryDirectory(dir=home) as tmp:
        tmp = Path(tmp)
        work = tmp / "vectors"
        work.mkdir()
        fast_atlas.build(home / "model" / "tokenizer.json", work / fast_atlas.NAME)
        fast = fast_atlas.QueryTokenizer(work / fast_atlas.NAME)
        for text in ("weather forecast", "서울시 대기질", "水質", "मौसम 2023", "eau à Paris"):
            ids = model.tokenizer.encode(text, add_special_tokens=False).ids
            if fast.ids(text) != [i for i in ids if i > 1]:
                raise ValueError("Query tokenizer disagrees with the document encoder")
        raw = np.memmap(tmp / "raw", dtype=np.int8, mode="w+", shape=(count, DIM))
        for i in range(0, count, batch):
            end = min(count, i + batch)
            raw[i:end] = model.documents([catalog.at(n) for n in range(i, end)])
            if i % (batch * 40) == 0:
                print(
                    "Embedded",
                    end,
                    "of",
                    count,
                    "in",
                    round(time.perf_counter() - start, 1),
                    "seconds",
                    flush=True,
                )
        raw.flush()
        print("Fitting spherical centroids", flush=True)
        centers = train(raw[apis:], rng)
        assignments = np.concatenate(
            [assign(raw[i : i + 4096], centers) for i in range(apis, count, 4096)]
        )
        ends = np.cumsum(np.bincount(assignments, minlength=len(centers))) + apis
        bounds = np.asarray([apis, *ends], dtype=np.int32)
        order = np.concatenate(
            [np.arange(apis), np.argsort(assignments, kind="stable") + apis]
        ).astype(np.int32)
        reverse = np.empty(count, dtype=np.int32)
        reverse[order] = np.arange(count, dtype=np.int32)
        for name, array in (
            ("order", order),
            ("reverse", reverse),
            ("bounds", bounds),
            ("centers", quantize(centers)),
        ):
            np.save(work / (name + ".npy"), array, allow_pickle=False)
        with (work / "docs.i8").open("wb") as dst:
            for i in range(0, count, 4096):
                dst.write(raw[order[i : i + 4096]].tobytes())
        meta = {
            "model": MODEL,
            "revision": REVISION,
            "schema": SCHEMA,
            "release": catalog.version,
            "records": count,
            "apis": apis,
            "dimensions": DIM,
            "seed": RNG,
            "clusters": len(centers),
            "zero_vectors": int((~raw.any(axis=1)).sum()),
            "hashes": {f.name: digest(f) for f in sorted(work.iterdir())},
            "build_seconds": round(time.perf_counter() - start, 2),
        }
        meta["directory"] = (
            "vectors-"
            + hashlib.sha256(json.dumps(meta["hashes"], sort_keys=True).encode()).hexdigest()[:16]
        )
        dest = home / meta["directory"]
        if not dest.exists():
            os.replace(work, dest)
        elif not all(digest(dest / name) == sha for name, sha in meta["hashes"].items()):
            raise ValueError("Existing vector generation is damaged.")
        (tmp / "index.json").write_text(json.dumps(meta, indent=2) + "\n")
        os.replace(tmp / "index.json", home / "index.json")
        print(json.dumps(meta, indent=2), flush=True)


def cosine(rows, query):
    if simsimd is not None:
        dist = simsimd.cdist(rows, query, metric="cosine", threads=1)
        return np.clip(1.0 - np.asarray(dist).reshape(-1), -1, 1)
    # Portable CPU path when the SIMD extension is unavailable.
    q = query.astype(np.float32)
    v = rows.astype(np.float32)
    return (v @ q) / np.maximum(np.linalg.norm(v, axis=1) * np.linalg.norm(q), 1e-12)


def top(scores, ids, k):
    """Break score ties by catalog ordinal including ties at the cutoff."""
    if len(scores) > k:
        cutoff = np.partition(scores, len(scores) - k)[-k]
        keep = np.flatnonzero(scores >= cutoff)
        scores, ids = scores[keep], ids[keep]
    order = np.lexsort((ids, -scores))[:k]
    return [(int(ids[i]), float(scores[i])) for i in order if scores[i] > 0]


class SemanticIndex:
    """Thread-safe read-only index. Filter and verify every proposal upstream."""

    def __init__(self, store, home=None):
        self.available = False
        self.reason = None
        self.meta = {}
        self.home = (
            Path(home)
            if home
            else (store.path.parent if hasattr(store, "path") else DATA) / "semantic"
        )
        try:
            self._open(store)
        except (
            OSError,
            ValueError,
            ImportError,
            KeyError,
            TypeError,
            EOFError,
            RuntimeError,
        ) as exc:
            self.reason = str(exc)
            return
        self.available = True

    def _open(self, store):
        meta = json.loads((self.home / "index.json").read_bytes())
        if (meta["release"], meta["schema"], meta["revision"], meta["records"], meta["apis"]) != (
            store.version,
            SCHEMA,
            REVISION,
            store.total,
            store.counts["apis"],
        ):
            raise ValueError("Semantic index is stale.")
        if not re.fullmatch(r"vectors-[0-9a-f]{16}", meta["directory"]):
            raise ValueError("Invalid vector generation.")
        folder = self.home / meta["directory"]
        from fast_atlas import NAME
        self.model = encoder(self.home / "model", folder / NAME if NAME in meta["hashes"] else None)

        def array(name):
            return np.load(folder / (name + ".npy"), allow_pickle=False, mmap_mode="r")

        self.apis, self.total = meta["apis"], meta["records"]
        self.order, self.reverse, self.bounds, self.centers = map(
            array, ("order", "reverse", "bounds", "centers")
        )
        self.docs = np.memmap(folder / "docs.i8", mode="r", dtype=np.int8, shape=(self.total, DIM))
        if (
            self.order.shape != (self.total,)
            or self.reverse.shape != self.order.shape
            or self.centers.shape != (meta["clusters"], DIM)
            or len(self.bounds) != len(self.centers) + 1
            or self.bounds[0] != self.apis
            or self.bounds[-1] != self.total
            or np.any(np.diff(self.bounds) < 0)
        ):
            raise ValueError("Invalid vector metadata.")
        self.meta = meta

    def search(self, q, kind="all", limit=20, probes=32):
        if not self.available or limit <= 0:
            return []
        if kind not in ("all", "api", "dataset"):
            raise ValueError("Unknown kind")
        query = self.model.query(q)
        if query is None:
            return []
        spans = []
        if kind != "dataset":
            spans.append((0, self.apis))
        if kind != "api":
            nearest = np.argsort(-cosine(self.centers, query), kind="stable")[: max(1, probes)]
            spans.extend(
                (self.bounds[k], self.bounds[k + 1])
                for k in nearest
                if self.bounds[k] < self.bounds[k + 1]
            )
        if not spans:
            return []
        scores = np.concatenate([cosine(self.docs[a:b], query) for a, b in spans])
        ids = np.concatenate([self.order[a:b] for a, b in spans])
        return top(scores, ids, limit)

    def similarities(self, q, ordinals):
        ids = list(dict.fromkeys(ordinals))
        if not self.available or not ids:
            return {}
        if min(ids) < 0 or max(ids) >= self.total:
            raise ValueError("Record outside the catalog.")
        query = self.model.query(q)
        if query is None:
            return {}
        scores = cosine(self.docs[self.reverse[ids]], query)
        return {int(n): float(v) for n, v in zip(ids, scores)}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--download", action="store_true", help="Fetch only the pinned public model data"
    )
    cli.add_argument(
        "--build",
        action="store_true",
        help="Encode the catalog and publish a new vector generation",
    )
    cli.add_argument(
        "--verify",
        action="store_true",
        help="Check model, index metadata, and all vector file hashes",
    )
    args = cli.parse_args()
    if args.download:
        download()
    if args.build or args.verify:
        catalog = Catalog()
        try:
            if args.build:
                build(catalog)
            if args.verify:
                idx = SemanticIndex(catalog)
                if not idx.available:
                    raise ValueError(idx.reason)
                for name, h in idx.meta["hashes"].items():
                    if digest(HOME / idx.meta["directory"] / name) != h:
                        raise ValueError("Bad vector file digest")
                print("Verified", catalog.total, "semantic vectors")
        finally:
            catalog.close()
    if not any(vars(args).values()):
        cli.print_help()
