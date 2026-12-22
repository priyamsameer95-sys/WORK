// Each filtered ID array is an immutable snapshot. Cache only the handful
// of featured positions, including misses, until that snapshot is discarded.
const explorePositions = new WeakMap();
function explorePosition(ids, id) {
  let positions = explorePositions.get(ids);
  if (!positions) {
    positions = new Map();
    explorePositions.set(ids, positions);
  }
  if (!positions.has(id)) positions.set(id, ids[id] === id ? id : ids.indexOf(id));
  return positions.get(id);
}

// Both lists already contain distinct, filtered IDs in display order. A search
// preserves each list's ranking. Only browsing can move reviewed items ahead.
function explorePage(groups, featured, from, limit, queried) {
  const total = groups.s.ids.length + groups.d.ids.length;
  if (from < 0 || from >= total || limit <= 0) return [];
  const end = Math.min(from + limit, total);
  const lead = [], removed = {s: [], d: []};
  if (!queried) {
    for (const {kind, id} of featured) {
      const position = explorePosition(groups[kind].ids, id);
      if (position < 0 || removed[kind].includes(position)) continue;
      lead.push({kind, id});
      removed[kind].push(position);
      if (lead.length === 4) break;
    }
    for (const positions of [removed.s, removed.d]) positions.sort((a, b) => a - b);
  }

  const page = lead.slice(from, end);
  const apis = groups.s.ids.length - removed.s.length;
  const datasets = groups.d.ids.length - removed.d.length;
  // Seek directly to any page. Every third slot is a dataset until one list
  // runs out, at which point the remaining list fills every available slot.
  const offset = Math.max(0, from - lead.length);
  let d = Math.min(datasets, Math.max(Math.floor(offset / 3), offset - apis));
  let s = offset - d;
  for (let i = offset; i < end - lead.length; i++) {
    const kind = s < apis && (i % 3 !== 2 || d >= datasets) ? 's' : 'd';
    let index = kind === 's' ? s++ : d++;
    // Translate back to original positions without copying the full catalog.
    for (const skip of removed[kind]) if (index >= skip) index++;
    page.push({kind, id: groups[kind].ids[index]});
  }
  return page;
}
