const run = document.getElementById("run");
const statusLine = document.getElementById("status");
const results = document.getElementById("results");
async function read(path, signal) {
  const response = await fetch(path, {credentials: "omit", redirect: "error", signal});
  if (!response.ok) throw new Error("Catalog request failed");
  return response.json();
}
function add(parent, tag, value) {
  const child = document.createElement(tag);
  child.textContent = value;
  parent.append(child);
  return child;
}
run.hidden = false;
run.addEventListener("click", async () => {
  run.disabled = true;
  results.replaceChildren();
  statusLine.textContent = "Searching the catalog…";
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 20000);
  try {
    const page = await read(document.getElementById("search").pathname + document.getElementById("search").search, controller.signal);
    const ids = ["water-001", "water-004"].filter(id =>
      page.items.some(item => item.kind === "api" && item.id === id));
    const guides = await Promise.all(ids.map(async id => {
      const guide = await read("/api/v2/records/api/" + id + "?include=guidance", controller.signal);
      if (guide.kind !== "api" || guide.id !== id || !guide.title || !guide.answer) throw new Error("Unexpected record");
      return guide;
    }));
    for (const guide of guides) {
      const entry = document.createElement("article");
      add(entry, "code", guide.id);
      add(entry, "h3", guide.title);
      add(entry, "p", guide.provider).className = "note";
      add(entry, "p", guide.answer);
      if (guide.caution) add(entry, "p", guide.caution).className = "note";
      add(entry, "a", "Read the guide").href = "/items/" + guide.id;
      results.append(entry);
    }
    statusLine.textContent = guides.length === 2
      ? "Choose water-001 for levels. Water-004 covers temperature and turbidity."
      : guides.length === 1 ? "Only one example appeared in the results. Review its scope below."
      : "Neither example appeared. Open the REST query to inspect current matches.";
  } catch {
    statusLine.textContent = "Couldn’t load the example. Try again or open the REST query.";
  } finally {
    clearTimeout(timer);
    run.disabled = false;
  }
});
