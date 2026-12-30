"""Offline English pairwise relevance scoring with the official MiniLM ONNX model.

Use on a short candidate list, after applying mandatory constraints. Logits
are uncalibrated evidence of relevance. Never infer eligibility from them.
"""

import argparse
from functools import lru_cache
import hashlib
import os
from pathlib import Path
import tempfile

ROOT = Path(__file__).resolve().parent
HOME = ROOT.parent / "catalog_runtime" / "rerank"
MODEL = "cross-encoder/ms-marco-MiniLM-L6-v2"
REVISION = "233902d25c440f23af6f7d6e94d2946bac0bee0a"
GRAPH = "model_qint8_arm64.onnx"
FILES = {
    GRAPH: ("onnx/" + GRAPH, "3573b6b9593cb2f75987a31815d409ca3dd8808629118fd20451bb1a5d90cec7"),
    "tokenizer.json": (
        "tokenizer.json",
        "d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66",
    ),
}
PAIR_LIMIT = 80
QUERY_LIMIT = 48
BATCH = 20


def checked(home, name):
    """Read validated bytes to prevent ONNX loading auxiliary paths."""
    content = (home / name).read_bytes()
    if hashlib.sha256(content).hexdigest() != FILES[name][1]:
        raise ValueError("Unexpected reranker checksum for " + name)
    return content


def download(home=HOME):
    """Only the explicit installation command connects to the model host."""
    from urllib.request import urlopen

    home.mkdir(parents=True, exist_ok=True)
    for name, (path, sha) in FILES.items():
        destination = home / name
        if destination.exists() and hashlib.sha256(destination.read_bytes()).hexdigest() == sha:
            continue
        with tempfile.TemporaryDirectory(dir=home) as tmp:
            with urlopen(
                f"https://huggingface.co/{MODEL}/resolve/{REVISION}/{path}", timeout=90
            ) as src:
                data = src.read(32 * 1024 * 1024)
            if hashlib.sha256(data).hexdigest() != sha:
                raise ValueError("Unexpected reranker download checksum for " + name)
            p = Path(tmp) / name
            p.write_bytes(data)
            os.replace(p, destination)


@lru_cache(maxsize=1)
def _load(home):
    graph = checked(home, GRAPH)
    tok_text = checked(home, "tokenizer.json").decode("utf8")
    import numpy
    from tokenizers import Tokenizer
    import onnxruntime as ort

    ort.disable_telemetry_events()
    tokenizer = Tokenizer.from_str(tok_text)
    if hasattr(tokenizer, "compile"):
        tokenizer = tokenizer.compile()
    options = ort.SessionOptions()
    options.intra_op_num_threads = 1
    options.inter_op_num_threads = 1
    options.add_session_config_entry("session.intra_op.allow_spinning", "0")
    options.log_severity_level = 3
    session = ort.InferenceSession(graph, sess_options=options, providers=["CPUExecutionProvider"])
    if {i.name for i in session.get_inputs()} != {"input_ids", "attention_mask", "token_type_ids"}:
        raise ValueError("Unexpected pair encoder inputs.")
    return tokenizer, session, numpy


class Reranker:
    """The caller handles fallback if this optional local model is unavailable."""

    revision = REVISION

    def __init__(self, home=HOME):
        self.available = False
        self.reason = None
        try:
            self.tokenizer, self.session, self.np = _load(Path(home))
        except (OSError, ImportError, ValueError, RuntimeError, AttributeError) as exc:
            self.reason = str(exc)
            return
        self.available = True

    def _predict(self, prefix, passages):
        np = self.np
        enc = self.tokenizer.encode_batch(passages, add_special_tokens=False)
        # The tokenizer template is [CLS] q [SEP] passage [SEP], padded on the right.
        # Preserve query tokens before truncating the document.
        width = min(PAIR_LIMIT, len(prefix) + max(len(e.ids) for e in enc) + 1)
        boundary = len(prefix)
        ids = np.zeros((len(enc), width), np.int64)
        mask = np.zeros_like(ids)
        types = np.zeros_like(ids)
        ids[:, :boundary] = prefix
        for i, e in enumerate(enc):
            tokens = e.ids[: width - boundary - 1]
            stop = boundary + len(tokens)
            ids[i, boundary:stop] = tokens
            ids[i, stop] = 102
            mask[i, : stop + 1] = 1
            types[i, boundary : stop + 1] = 1
        result = self.session.run(
            None, {"input_ids": ids, "token_type_ids": types, "attention_mask": mask}
        )[0]
        if result.shape != (len(enc), 1) or not np.isfinite(result).all():
            raise RuntimeError("Invalid pair scores.")
        return result[:, 0].tolist()

    def score(self, q, passages):
        """One raw model logit per passage, in input order, or [] when disabled."""
        if not self.available:
            return []
        if not isinstance(q, str) or isinstance(passages, (str, bytes)):
            raise ValueError("Expected text query and a sequence of text passages.")
        texts = list(passages)
        if not texts:
            return []
        if any(not isinstance(t, str) for t in texts):
            raise ValueError("Passages must be text.")
        query = self.tokenizer.encode(q[:1024], add_special_tokens=False).ids[:QUERY_LIMIT]
        prefix = [101] + query + [102]
        scores = []
        for i in range(0, len(texts), BATCH):
            scores.extend(self._predict(prefix, [p[:2048] for p in texts[i : i + BATCH]]))
        return scores


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--download", action="store_true", help="Retrieve the two pinned public model files."
    )
    args = parser.parse_args()
    if args.download:
        download()
    model = Reranker()
    if not model.available:
        raise SystemExit(model.reason)
    query = "How do I turn a street address into coordinates?"
    scores = model.score(
        query,
        [
            "Geocoding maps postal addresses to latitude and longitude.",
            "A database of animal species and bird calls.",
        ],
    )
    if len(scores) != 2 or scores[0] <= scores[1]:
        raise SystemExit("Reranker self-check failed.")
    print(MODEL, REVISION, model.session.get_providers(), scores)
