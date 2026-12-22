"""Test Explore pagination without loading any catalog files."""
import subprocess
import unittest
from pathlib import Path


class ExploreTests(unittest.TestCase):
    def check(self, tests):
        source = Path(__file__).with_name('explore.js').read_text()
        result = subprocess.run(
            ['node', '-'], input=source + """
const assert = require('node:assert/strict');
const api = id => ({kind:'s', id});
const data = id => ({kind:'d', id});
const lists = (s, d) => ({s:{ids:Uint32Array.from(s)}, d:{ids:Uint32Array.from(d)}});
""" + tests, text=True, timeout=15, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_queried_preserves_order_and_empty_results(self):
        self.check("""
const groups = lists([9, 2, 17, 6, 3], [14, 8, 6, 9]);
const featured = [api(6), data(9), api(17)];
const expected = [api(9), api(2), data(14), api(17), api(6), data(8), api(3), data(6), data(9)];
assert.deepEqual(explorePage(groups, featured, 0, 20, true), expected);
assert.deepEqual(explorePage(groups, featured, 0, 0, true), []);
for (const queried of [true, false]) {
  assert.deepEqual(explorePage(lists([], []), featured, 0, 6, queried), []);
  assert.deepEqual(explorePage(groups, featured, 9, 8, queried), []);
  assert.deepEqual(explorePage(lists([], [12]), featured, 0, 5, queried), [data(12)]);
  assert.deepEqual(explorePage(lists([12], []), featured, 0, 5, queried), [api(12)]);
}
""")

    def test_filtered_lead_is_capped_distinct_and_skipped_in_tail(self):
        self.check("""
const groups = lists([4, 0, 8, 1, 3, 2], [8, 2, 4, 7, 1]);
const featured = [api(99), {...api(8), provider:'example'}, api(8), data(8),
                  data(123), api(0), data(1), api(2)];
const expected = [api(8), data(8), api(0), data(1),
                  api(4), api(1), data(2), api(3), api(2), data(4), data(7)];
assert.deepEqual(explorePage(groups, featured, 0, 100, false), expected);
// Fresh filter snapshot must not reuse eligibility from a previous one.
assert.deepEqual(explorePage(lists([2], [7]), featured, 0, 8, false), [api(2), data(7)]);
assert.deepEqual(explorePage(groups, featured, 2, 5, false), expected.slice(2, 7));
""")

    def test_arbitrary_offsets_and_back_restore(self):
        self.check("""
// Reference interleave walks from the beginning, including very uneven lists.
for (let a = 0; a <= 9; a++) for (let b = 0; b <= 9; b++) {
  const input = lists(Array.from({length:a}, (_, i) => i),
                      Array.from({length:b}, (_, i) => i));
  const featured = [api(3), data(1), api(2), api(0), data(5)];
  for (const queried of [true, false]) {
    const s = Array.from(input.s.ids, api), d = Array.from(input.d.ids, data);
    const expected = [];
    if (!queried) for (const {kind, id} of featured) {
      const list = kind === 's' ? s : d;
      const i = list.findIndex(x => x.id === id);
      if (i >= 0) expected.push(...list.splice(i, 1));
      if (expected.length === 4) break;
    }
    while (s.length || d.length) expected.push(...s.splice(0, 2), ...d.splice(0, 1));
    for (let from = a + b; from >= 0; from--) {
      assert.deepEqual(explorePage(input, featured, from, 5, queried), expected.slice(from, from+5));
      assert.deepEqual(explorePage(input, featured, 0, from, queried), expected.slice(0, from));
    }
  }
}
""")

    def test_large_catalog_reuses_membership_and_seeks_directly(self):
        self.check("""
const groups = lists([1, 2], []);
const size = 1000000;
const ids = Uint32Array.from({length:size}, (_, i) => size - i);
let scans = 0, reads = 0;
groups.d.ids = new Proxy(ids, {
  get(target, key) {
    if (key === 'indexOf') return id => { scans++; return target.indexOf(id); };
    if (++reads > 100) throw Error('Unexpected full traversal');
    return target[key];
  }
});
for (const from of [0, 100, size-1, 500, size-1]) {
  const page = explorePage(groups, [data(2), data(size+1)], from, 4, false);
  if (from === size-1) assert.deepEqual(page, [data(4), data(3), data(1)]);
}
assert.ok(scans <= 2);
""")


if __name__ == '__main__':
    unittest.main()
