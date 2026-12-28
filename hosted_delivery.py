"""Version just the new hosted assets. Previous tabs keep their original URLs."""
import hashlib
import json
import re

from first_search import inline, substitute


def search_client(source):
    # The compact worker already covers both collections. On a persistent error
    # preserve API, reviewed task and public-source hits and use the existing
    # partial-results notice and Retry datasets action. Never start either bulk
    # download. The offline edition still has its complete indexes.
    source = substitute(source, "  if(fast){\n    if(pair.flags&1){",
                        """  if(fast){
    if(fast.partial)unavailable.push('Part of the dataset index');
    if(pair.flags&1){""")
    start = source.index("  const settled=await Promise.allSettled([coreLookup(pair),searchMetadata(pair)]);")
    end = source.index("  return {ids:mergeDatasetHits(...hits,pair),unavailable};", start)
    return substitute(source, source[start:source.index("\n", end)], """  unavailable.push('Dataset search');
  return {ids:mergeDatasetHits(null,null,pair),unavailable};""")


def search_worker(source):
    # Retry inside the shared load promise. A warm-up and a submitted search
    # use the same request. Keep the two attempts within the 18s UI deadline.
    source = substitute(source, "async function loadDatasetShard(digest) {",
                        "async function loadDatasetShard(digest, retry = false) {")
    source = substitute(source, "fetch('/records/lookup/'+digest+'.bin', {signal:AbortSignal.timeout(12000)})",
                        """fetch('/records/lookup/'+digest+'.bin', {
    signal: AbortSignal.timeout(retry ? 5000 : 12000),
    cache: retry ? 'reload' : 'default'
  })""")
    # A failed posting list is empty for this query only. A missing required
    # term cannot broaden a match. Keep verified matches from the other
    # lists, mark counts incomplete and never reuse a partial result.
    source = substitute(source, "    const rows = new Map();\n    await Promise.all([...keys].map(async key => {",
                        """    const rows = new Map();
    let partial = false;
    await Promise.all([...keys].map(async key => {""")
    source = substitute(source, "      const text = await read(manifest['@'+key] ? '@'+key : bucket(key));",
                        """      let text;
      try { text = await read(manifest['@'+key] ? '@'+key : bucket(key)); }
      catch {
        partial = true;
        rows.set(key, []);
        return;
      }""")
    source = substitute(source, "    return rows;\n  }\n  const variants",
                        "    return {rows, partial};\n  }\n  const variants")
    source = substitute(source, "    const rows = await postings(keys);",
                        "    const {rows, partial} = await postings(keys);")
    source = substitute(source, "          let previous = start;",
                        """          if (hashes && !hashes.length) continue;
          let previous = start;""")
    source = substitute(source, "return {ids:Uint32Array.from(hits), scores:",
                        "return {partial, ids:Uint32Array.from(hits), scores:")
    return substitute(source, "  const find = datasetReader(rules,manifest,loadDatasetShard,datasetTerms);",
                      """  async function readShard(digest) {
    try { return await loadDatasetShard(digest); }
    catch { return loadDatasetShard(digest, true); }
  }
  const find = datasetReader(rules,manifest,readShard,datasetTerms);""")


def preview_client(source):
    # Only fixed UI markup passes through the HTML parser. Keep the original
    # JSON spelling for Copy, including numbers beyond JavaScript precision.
    source = substitute(source, "function manualTrial(help,seed='',advanced=false){", """function providerText(container, value, label, original) {
  container.innerHTML = code(' ', label);
  const pre = container.querySelector('pre');
  pre.textContent = text(value);
  if (original != null) pre.copySource = original;
}
function manualTrial(help,seed='',advanced=false){""")
    source = substitute(source, """        output.innerHTML=code(body,'Copy response');
        if(wire.rawJSON)output.querySelector('pre').copySource=wire.rawJSON;""",
                        "        providerText(output,body,'Copy response',wire.rawJSON);")
    source = substitute(source, """'<div class="part jsonView">'+code(printable,'Copy '+fmt)+'</div>'""",
                        """'<div class="part jsonView"></div>'""")
    return substitute(source, """  if(raw&&fmt==='JSON'&&status.rawJSON){
    const pre=host.querySelector?.('.jsonView pre');
    if(pre)pre.copySource=status.rawJSON;
  }""", """  if(raw)providerText(host.querySelector('.jsonView'),printable,'Copy '+fmt,
                      fmt==='JSON'?status.rawJSON:undefined);""")


def native_dialog_buttons(doc):
    # Keep the existing focus order and icon layout. Explicit form ownership
    # lets Close bypass the required checkbox and the guide export handler.
    for name, button in (("terms", '<button type="button"'), ("info", "<button")):
        dialog = f'<dialog id="{name}" aria-labelledby="{name}Title">'
        form = f'<form method="dialog" id="close-{name}" hidden></form>'
        doc = substitute(doc, dialog, dialog + form)
        old = button + """ class="icon" aria-label="Close" onclick="this.closest('dialog').close()">"""
        new = f'<button type="submit" form="close-{name}" class="icon" aria-label="Close">'
        doc = substitute(doc, old, new)
    return doc


def publish_delivery(site):
    """Patch the final ranked edition and both references to each preload."""
    home = site / "index.html"
    doc = native_dialog_buttons(home.read_text())
    entry = re.search(r'const assets = (\{.+\});', doc)
    assets = json.loads(entry[1])
    for kind, transform in (("worker", search_worker), ("search", search_client),
                            ("preview", preview_client)):
        pattern = rf'data-{kind}="/(records/ui/([a-z]+)-[0-9a-f]+\.js)"'
        match = re.search(pattern, doc)
        old, prefix = match.groups()
        data = transform((site / old).read_text()).encode()
        name = f"records/ui/{prefix}-{hashlib.sha256(data).hexdigest()[:20]}.js"
        (site / name).write_bytes(data)
        doc = substitute(doc, match[0], f'data-{kind}="/{name}"')
        if kind != "worker":
            assets["scripts"][assets["scripts"].index("/" + old)] = "/" + name
    home.write_text(substitute(doc, entry[0], "const assets = " + inline(assets) + ";"))
