"""Exact query-time tokenizer for the pinned multilingual Unigram encoder.

A 500k-token vocabulary is slow to compile on each new worker. At build time
index its pieces by prefix. At serving time the original normalizer first maps
the input to characters, then the native Unigram solver sees every vocabulary
piece that could occur. No model weights, scores or token IDs change.
"""
from contextlib import closing
import json
from pathlib import Path
import sqlite3

WIDTH = 5
NAME = "query.sqlite"


def build(source, destination):
    config = json.loads(Path(source).read_bytes())
    model = config["model"]
    if model["type"] != "Unigram" or model["unk_id"] != 1 or model.get("byte_fallback"):
        raise ValueError("Unsupported Atlas tokenization model")
    vocab = model["vocab"]
    singles = {word: (idx, score) for idx, (word, score) in enumerate(vocab) if len(word) == 1}
    if set(singles) != set("".join(word for word, _ in vocab)):
        raise ValueError("Incomplete character vocabulary")
    # Character-only model preserves special tokens, Unicode normalization,
    # punctuation splitting and the exact Metaspace pretokenizer.
    model["vocab"] = vocab[:2] + [[word, score] for word, (_, score) in singles.items()]
    db = sqlite3.connect(destination)
    try:
        db.executescript("""
            PRAGMA journal_mode=OFF;
            CREATE TABLE config(chars TEXT, singles TEXT);
            CREATE TABLE pieces(prefix TEXT, piece TEXT, id INTEGER, score REAL,
                                PRIMARY KEY(prefix, piece)) WITHOUT ROWID;
        """)
        db.execute("INSERT INTO config VALUES(?,?)", (json.dumps(config), json.dumps(singles)))
        db.executemany("INSERT INTO pieces VALUES(?,?,?,?)", sorted(
            (word[:WIDTH], word, idx, score)
            for idx, (word, score) in enumerate(vocab) if idx > 1 and len(word) > 1
        ))
        db.commit()
    finally:
        db.close()


class QueryTokenizer:
    def __init__(self, path):
        from tokenizers import Tokenizer
        self.uri = Path(path).resolve().as_uri() + "?immutable=1&mode=ro"
        with closing(sqlite3.connect(self.uri, uri=True)) as db:
            config, singles = db.execute("SELECT * FROM config").fetchone()
        self.singles = json.loads(singles)
        self.special = json.loads(config)["model"]["vocab"][:2]
        self.chars = Tokenizer.from_str(config).compile()

    def ids(self, text):
        from tokenizers import Tokenizer, models
        # Unknown characters cannot belong to a longer piece. Like [UNK] and
        # [PAD], they split the graph and are excluded from the embedding.
        chars = self.chars.tokenize(text, add_special_tokens=False)
        parts = "".join(c if len(c) == 1 else "\0" for c in chars).split("\0")
        pieces = {self.singles[c][0]: (c, self.singles[c][1]) for c in set(chars) if len(c) == 1}
        prefixes = {part[i:i+n] for part in parts for n in range(2, WIDTH+1)
                    for i in range(len(part)-n+1)}
        keys = list(prefixes)
        # Query prefixes and SQLite bindings live only for this lookup.
        with closing(sqlite3.connect(self.uri, uri=True)) as db:
            for i in range(0, len(keys), 500):
                chunk = keys[i:i+500]
                sql = "SELECT piece,id,score FROM pieces WHERE prefix IN (" + ",".join("?" * len(chunk)) + ")"
                for word, idx, score in db.execute(sql, chunk):
                    if any(word in part for part in parts):
                        pieces[idx] = (word, score)
        if not pieces:
            return []
        ids = [0, 1, *sorted(pieces)]
        vocab = [tuple(v) for v in self.special] + [pieces[i] for i in ids[2:]]
        tokenizer = Tokenizer(models.Unigram(vocab, unk_id=1)).compile()
        return [ids[i] for part in parts if part
                for i in tokenizer.encode(part, add_special_tokens=False).ids if i > 1]
