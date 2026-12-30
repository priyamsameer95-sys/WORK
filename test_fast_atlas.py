"""Parity checks for production's query vocabulary, using only local model files."""
import json
import random
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import fast_atlas

ROOT = Path(__file__).resolve().parent
MODEL = ROOT / "catalog_runtime" / "semantic" / "model"


class QueryIndexChecks(unittest.TestCase):
    def test_unsupported_model_fails_before_publication(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "tokenizer.json"
            dest = Path(tmp) / fast_atlas.NAME
            src.write_text(json.dumps({"model": {"type": "WordPiece"}}))
            with self.assertRaises(ValueError):
                fast_atlas.build(src, dest)
            self.assertFalse(dest.exists())


@unittest.skipUnless((MODEL / "tokenizer.json").is_file(), "Requires the pinned offline tokenizer")
class TokenizerParity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from tokenizers import Tokenizer
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.path = Path(tmp.name) / fast_atlas.NAME
        source = MODEL / "tokenizer.json"
        fast_atlas.build(source, cls.path)
        cls.fast = fast_atlas.QueryTokenizer(cls.path)
        cls.original = Tokenizer.from_file(str(source)).compile()

    def test_same_ids_under_concurrency(self):
        samples = [
            "", "  ", "weather", "water-001", "ß\x00Straße", "  A_A/B...29.9% ",
            "산업별 취업자 현황", "東京 水道", "食物中毒", "château", "Санкт-Петербург",
            "مناخ دبي", "आज मौसम अच्छा है", "A[UNK]站[PAD]🚲", "a" * 200, "▁▁ß",
            "WHO foodborne disability adjusted life years under five",
        ]
        # Probe competing segmentations, multilingual phrases and long pieces.
        vocab = json.loads((MODEL / "tokenizer.json").read_bytes())["model"]["vocab"]
        samples.append(max((word for word, _ in vocab), key=len))
        rng = random.Random(7389)
        for n in range(320):
            samples.append(" ".join(rng.choice(vocab)[0] for _ in range(n % 13 + 1)))
        with ThreadPoolExecutor(max_workers=3) as workers:
            for q, got in zip(samples, workers.map(self.fast.ids, samples)):
                want = self.original.encode(q, add_special_tokens=False).ids
                self.assertEqual(got, [i for i in want if i > 1], q)

    def test_embedding_parity(self):
        from atlas_engine.semantics import Encoder
        reference = Encoder(MODEL)
        optimized = Encoder(MODEL, self.path)
        for query in ("weather", "groundwater in India", "천문 관측", "😀", "[UNK]"):
            expected, actual = reference.query(query), optimized.query(query)
            if expected is None:
                self.assertIsNone(actual)
            else:
                self.assertEqual(expected.tobytes(), actual.tobytes())


if __name__ == "__main__":
    unittest.main()
