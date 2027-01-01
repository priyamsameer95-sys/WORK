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

const setup = document.getElementById("setup");
const copy = document.getElementById("copy-setup");
const note = document.getElementById("copy-note");
const endpoint = document.getElementById("mcp-url");
const tabs = document.getElementById("clients");
const panel = document.getElementById("config-panel");
const template = document.getElementById("template");
const connector = document.querySelector("[data-ai-page]");
const preview = ["localhost", "127.0.0.1", "[::1]"].includes(location.hostname);
const publishedEndpoint = endpoint.textContent;
const localNote = document.getElementById("local-note");
const request = JSON.stringify({jsonrpc:"2.0",id:1,method:"tools/call",params:{name:"search_catalog",arguments:{query:"groundwater",limit:1}}});

function clientOptions() {
  const local = preview && connector?.dataset.aiSelectedTarget !== "public";
  const url = local ? location.origin + "/api/mcp" : publishedEndpoint;
  endpoint.textContent = url;
  localNote.hidden = !local;
  localNote.textContent = local ? "Local preview. Use a client on this computer. Hosted connectors cannot reach localhost." : "";
  const config = JSON.stringify({mcpServers:{commonindices:{url}}}, null, 2);
  return [
    ["Cursor", "Merge this entry into your MCP settings in .cursor/mcp.json, then enable Common Indices.", config],
    ["Claude Desktop", local ? "Add this entry to claude_desktop_config.json under mcpServers. The local bridge requires Node and mcp-remote. Restart Claude Desktop." :
      "Add a custom connector named Common Indices and paste this URL.", local ?
        JSON.stringify({mcpServers:{commonindices:{command:"npx",args:["mcp-remote",url,"--allow-http"]}}},null,2) : url],
    ["Codex CLI", "Run this command in a terminal, then start a new Codex session.", "codex mcp add commonindices --url " + url],
    ["n8n", "Paste this URL into an MCP Client Tool with Streamable HTTP and no authentication. The downloadable workflow starts with a localhost URL. Set both MCP Client Tool URLs before running it.", url],
    ["Dify", "Add this endpoint to an HTTP MCP server. Alternatively import the OpenAPI document below.", url],
    ["cURL", "Run this command to search without a key or session.", "curl -sS '" + url + "' -H 'Content-Type: application/json' -H 'Accept: application/json, text/event-stream' --data '" + request + "'"]
  ];
}
let choices = clientOptions();
let selected = 0;
function selectClient(index) {
  selected = index;
  const [title, hint, text] = choices[index];
  Array.from(tabs.children).forEach((button,i) => {
    button.setAttribute("aria-selected", String(i === index));
    button.tabIndex = i === index ? 0 : -1;
  });
  panel.setAttribute("aria-labelledby",tabs.children[index].id);
  setup.textContent = text;
  document.getElementById("instructions").textContent = hint;
  template.hidden = title !== "n8n";
  copy.textContent = text === endpoint.textContent ? "Copy endpoint" : title === "Codex CLI" || title === "cURL" ? "Copy command" : "Copy setup";
  note.textContent = "";
}
choices.forEach(([title],i) => {
  const button = add(tabs, "button", title);
  button.id = "client-" + i;
  button.setAttribute("role","tab");
  button.setAttribute("aria-controls",panel.id);
  button.onclick = () => selectClient(i);
  button.onkeydown = event => {
    const next = {ArrowRight:(i+1)%choices.length,ArrowLeft:(i+choices.length-1)%choices.length,Home:0,End:choices.length-1}[event.key];
    if (next === undefined) return;
    event.preventDefault();
    selectClient(next);
    tabs.children[next].focus();
  };
});
tabs.hidden = false;
selectClient(0);
connector?.addEventListener("ci:ai-target", () => {
  choices = clientOptions();
  selectClient(selected);
});
function copier(button, target, message) {
  button.hidden = false;
  button.onclick = async () => {
    try {
      await navigator.clipboard.writeText(target.textContent);
      message.textContent = "Copied.";
    } catch {
      window.getSelection()?.selectAllChildren(target);
      message.textContent = "Text selected. Copy it manually.";
    }
  };
}
copier(copy, setup, note);
copier(document.getElementById("copy-prompt"),document.getElementById("test-prompt"),document.getElementById("prompt-note"));

const trace = document.getElementById("trace");
trace.hidden = false;
trace.onclick = async () => {
  const status = document.getElementById("trace-status");
  const out = document.getElementById("trace-result");
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 20000);
  trace.disabled = true;
  out.replaceChildren();
  try {
    status.textContent = "Searching for a quarterly levels source…";
    const query = new URLSearchParams({q:"groundwater levels in Rajasthan over the last five years",type:"api",limit:"5"});
    const page = await read("/api/v1/search?" + query, controller.signal);
    const found = page.results.find(row => row.type === "api" && row.id === "water-001");
    if (!found) {
      status.textContent = "The expected source was absent. No other source was substituted.";
      return;
    }
    status.textContent = "Checking the selected record…";
    const data = await read("/api/v2/records/api/" + encodeURIComponent(found.id) + "?include=guidance",controller.signal);
    if (data.id !== found.id || data.kind !== found.type || data.source !== found.source_url) throw Error();
    add(out,"h3",data.title + " · " + data.id);
    add(out,"p",data.provider + " · " + (data.sourceHost || new URL(data.source).hostname));
    add(out,"p",data.coverageNote || found.scopeNote || "Check the observation period with the publisher.");
    if (data.preparedRequest) {
      const {method, endpoint, inputs, output} = data.preparedRequest;
      add(out,"code",method + " " + endpoint + "?" + new URLSearchParams(inputs)).className="sample";
      add(out,"p","Expected fields include " + output.exampleFields.join(", ") + ".");
    }
    add(out,"a",data.actionLabel || "Open the record").href = data.actionUrl || "/record/api/" + encodeURIComponent(data.id);
    status.textContent = "Two catalog reads completed over REST. No provider request was sent.";
  } catch {
    status.textContent = "Could not confirm the same source in both reads. Try again.";
  } finally {
    trace.disabled = false;
    clearTimeout(timer);
  }
};
