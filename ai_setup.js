/* The same connector panel works in a dialog and at the developer guide URL. */
(() => {
  const production = "https://commonindices.com";
  const preview = ["localhost", "127.0.0.1", "[::1]"].includes(location.hostname);
  const protocolVersion = "2025-11-25";
  const localTools = ["search_catalog", "get_record_details", "check_source_health"];
  const methods = {
    mcp: {
      path: "/api/mcp",
      instruction: "In your AI tool, add a remote MCP server. Choose Streamable HTTP and no authentication.",
      label: "Copy server URL",
      copied: "Server URL copied. Finish setup in your AI tool.",
    },
    openapi: {
      path: "/agents/openapi.json",
      instruction: "In a tool that supports OpenAPI, import this schema by URL and choose no authentication.",
      label: "Copy schema URL",
      copied: "Schema URL copied. Finish setup in your AI tool.",
    },
  };
  const glyphs = {
    plug: '<path d="M8.6 7V2.8m6.8 4.2V2.8M5 7h14m-12.5 0v3.7a5.5 5.5 0 0 0 11 0V7M12 16.2v1A3.8 3.8 0 0 1 8.2 21H6"/>',
    close: '<path d="m6 6 12 12M6 18 18 6"/>',
    copy: '<rect x="8" y="8" width="12" height="13" rx="2"/><path d="M15 5V4a1 1 0 0 0-1-1H5a2 2 0 0 0-2 2v10a1 1 0 0 0 1 1h1"/>',
    out: '<path d="M5 19 19 5M6 5h13v13"/>',
  };
  const icon = name => `<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${glyphs[name]}</svg>`;
  const description = "Connect a compatible AI tool to find and cite APIs and datasets. Choose a connection method below, then follow the setup guide for your client. Catalogue access is read-only and needs no API key.";
  const caveat = "Cite the provider and flag any unconfirmed access or coverage.";

  function promptFor({title, provider, id, query}) {
    if (id === "community-0") {
      return "Use Common Indices to find the Open-Meteo forecast API. Cite the source and check limits for non-commercial use.";
    }
    if (title) {
      return `Use Common Indices to look up “${title}”${provider ? " from " + provider : ""}${id ? " (" + id + ")" : ""}. ${caveat}`;
    }
    const topic = query ? `find public APIs and datasets for “${query}”` : "find a groundwater API for Rajasthan";
    return `Use Common Indices to ${topic}. ${caveat}`;
  }

  function taskPrompts(context) {
    const {title, provider, id, query} = context;
    const source = title ? `“${title}”${provider ? " from " + provider : ""}${id ? " (" + id + ")" : ""}` : "";
    const topic = query ? `“${query}”` : "groundwater levels in Rajasthan";
    return {
      discover: promptFor(context),
      compare: source
        ? `Use Common Indices to compare ${source} with one public alternative. Compare publisher, coverage, access and reuse terms. Cite each provider and flag any unknowns.`
        : `Use Common Indices to compare public APIs and datasets for ${topic}. Compare publisher, coverage, access and reuse terms. Cite each provider and flag any unknowns.`,
      verify: `Use Common Indices to check the documented coverage and access for ${source || "a relevant source for " + topic}. Report geography, dates, access requirements and reuse terms. Cite the provider and label evidence that is missing or unconfirmed.`,
      cite: `Use Common Indices to prepare a citation and a short source summary for ${source || "a relevant source for " + topic}. Include the publisher, title, identifier and original source URL when available. Flag any details you cannot verify.`,
    };
  }

  function field(value, limit) {
    return (value || "").replace(/\s+/g, " ").trim().slice(0, limit);
  }

  function contextFor(trigger) {
    const route = new URLSearchParams(location.hash.slice(1));
    const record = document.querySelector("#detail:not([hidden])");
    const recordPath = /^\/record\/(?:api|dataset)\/([^/]+)$/.exec(location.pathname);
    const title = trigger.dataset.aiTitle || record?.querySelector("h1")?.textContent ||
      (recordPath ? document.querySelector("main h1")?.textContent : "");
    return {
      title: field(title, 260),
      provider: field(trigger.dataset.aiProvider, 160),
      id: field(trigger.dataset.aiId || recordPath?.[1], 200),
      query: field(route.get("q"), 200),
    };
  }

  async function copy(target, status, message) {
    const text = target.textContent;
    try {
      await navigator.clipboard.writeText(text);
      if (target.textContent === text && status.isConnected) status.textContent = message;
    } catch {
      if (target.textContent !== text || !target.isConnected) return;
      target.focus();
      window.getSelection()?.selectAllChildren(target);
      status.textContent = "Text selected. Copy it manually.";
    }
  }

  // Only fixed operations reach the loopback server after the user chooses Check.
  async function checkMcp(signal) {
    async function rpc(method, params, id) {
      const response = await fetch("/api/mcp", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "Accept": "application/json, text/event-stream",
          "MCP-Protocol-Version": protocolVersion,
        },
        body: JSON.stringify({jsonrpc: "2.0", method, params, id}),
        mode: "same-origin", credentials: "omit", cache: "no-store", redirect: "error", signal,
      });
      if (id === undefined && response.status === 202) return;
      if (!response.ok || id === undefined) throw new Error("MCP request failed");
      const data = await response.json();
      if (data.jsonrpc !== "2.0" || data.id !== id || !data.result || data.error) {
        throw new Error("Unexpected MCP response");
      }
      return data.result;
    }

    const hello = await rpc("initialize", {
      protocolVersion,
      capabilities: {},
      clientInfo: {name: "common-indices-preview", version: "1"},
    }, 1);
    if (hello.protocolVersion !== protocolVersion ||
        hello.serverInfo?.name !== "common-indices" || !hello.capabilities?.tools) {
      throw new Error("Unexpected MCP server");
    }
    await rpc("notifications/initialized", {});
    const {tools} = await rpc("tools/list", {}, 2);
    if (!Array.isArray(tools) || !localTools.every(name => tools.some(tool =>
      tool.name === name && tool.annotations?.readOnlyHint === true))) {
      throw new Error("Expected read-only tools are unavailable");
    }
    return "Local MCP replied and listed the three core read-only catalogue tools. Finish setup in your AI tool.";
  }

  async function checkOpenApi(signal) {
    const response = await fetch(methods.openapi.path, {
      mode: "same-origin", credentials: "omit", cache: "no-store", redirect: "error", signal,
    });
    if (!response.ok) throw new Error("Schema request failed");
    const schema = await response.json();
    if (!/^3\./.test(schema.openapi || "") ||
        schema.paths?.["/api/v1/search"]?.get?.operationId !== "searchCommonIndicesCompact" ||
        schema.paths?.["/api/v1/records/{id}"]?.get?.operationId !== "getCommonIndicesRecord" ||
        !Array.isArray(schema.servers) || !schema.servers.some(server => server.url === production)) {
      throw new Error("Unexpected OpenAPI schema");
    }
    return "Local schema loaded with catalogue search and record operations. It points to the public catalogue.";
  }

  function wireCheck(panel) {
    const button = panel.querySelector(".ci-ai-check");
    if (!button) return () => {};
    const status = panel.querySelector(".ci-ai-check-status");
    let method;
    let active;

    button.addEventListener("click", async () => {
      if (!preview || button.hidden || active) return;
      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), 8000);
      active = controller;
      button.disabled = true;
      status.dataset.state = "pending";
      status.textContent = "Checking this preview…";
      try {
        const outcome = await (method === "mcp" ? checkMcp : checkOpenApi)(controller.signal);
        if (active !== controller) return;
        status.dataset.state = "success";
        status.textContent = outcome;
      } catch {
        if (active !== controller) return;
        status.dataset.state = "error";
        status.textContent = controller.signal.aborted
          ? "The check timed out. Try again with the preview running."
          : "Could not verify this preview. Check that the local server is running and try again.";
      } finally {
        clearTimeout(timer);
        if (active === controller) {
          active = null;
          button.disabled = false;
        }
      }
    });

    return (key, local) => {
      active?.abort();
      active = null;
      method = key;
      button.hidden = !local;
      button.disabled = false;
      button.textContent = key === "mcp" ? "Check local MCP" : "Check local schema";
      status.textContent = "";
      delete status.dataset.state;
    };
  }

  function render(panel, context, {
    dialog = false, onClose, direct = false, method = "mcp", target = preview ? "local" : "public",
  } = {}) {
    const heading = direct ? "Use with AI" : "Connect AI";
    const promptLabel = direct ? "Prompt for a connected AI tool" :
      context.title ? "Ask about this source" : context.query ? "Ask about these results" : "Try it after setup";
    const prompt = `<div class="ci-ai-prompt">
      <strong>${promptLabel}</strong>
      <label class="ci-ai-task">
        <span>Choose a task</span>
        <select>
          <option value="discover">${context.title ? "Inspect this source" : "Find a source"}</option>
          <option value="compare">Compare sources</option>
          <option value="verify">Check access and coverage</option>
          <option value="cite">Prepare a citation</option>
        </select>
      </label>
      <p tabindex="-1" class="ci-ai-prompt-text" aria-live="polite"></p>
      <div class="ci-ai-actions">
        <button type="button" class="ci-ai-copy-prompt${direct ? " ci-ai-primary" : ""}">${icon("copy")}Copy prompt</button>
        ${dialog ? `<a href="/agents#connect" target="_blank" rel="noopener" data-ai-guide>Setup guide${icon("out")}</a>` : '<a href="#connect">Setup by client</a>'}
      </div>
      <p class="ci-ai-prompt-status" role="status"></p>
    </div>`;
    const setup = `<div class="ci-ai-methods" role="group" aria-label="Connection method">
      <button type="button" data-ai-method="mcp">MCP</button>
      <button type="button" data-ai-method="openapi">OpenAPI</button>
    </div>
    <div class="ci-ai-instructions">
      <p class="ci-ai-instruction"></p>
      ${preview ? `<div class="ci-ai-target" role="group" aria-label="Endpoint">
        <button type="button" data-ai-target="local">This computer</button>
        <button type="button" data-ai-target="public">Public service</button>
      </div>` : ""}
      <code tabindex="0" class="ci-ai-endpoint"></code>
      <div class="ci-ai-endpoint-actions">
        <button type="button" class="ci-ai-copy-endpoint${direct ? "" : " ci-ai-primary"}">${icon("copy")}<span></span></button>
        ${preview ? '<button type="button" class="ci-ai-check" hidden></button>' : ""}
      </div>
      <p class="ci-ai-copy-status" role="status"></p>
      ${preview ? '<p class="ci-ai-local"></p><p class="ci-ai-check-status" role="status"></p>' : ""}
    </div>`;
    panel.classList.toggle("ci-ai-context", direct);
    panel.innerHTML = `<div class="ci-ai-heading">
      <${dialog ? "h2" : "h1"} id="ci-ai-title">${icon("plug")}${heading}</${dialog ? "h2" : "h1"}>
      ${dialog ? `<button class="ci-ai-close" type="button" aria-label="Close setup" autofocus>${icon("close")}</button>` : ""}
    </div>
    ${direct ? prompt + '<div class="ci-ai-connect-note"><strong>Need to connect first?</strong><p>Enable read-only catalogue access. No API key needed.</p></div>' + setup : `<p>${description}</p>${setup}${prompt}`}`;
    const endpoint = panel.querySelector(".ci-ai-endpoint");
    const copyEndpoint = panel.querySelector(".ci-ai-copy-endpoint");
    const copyStatus = panel.querySelector(".ci-ai-copy-status");
    const promptText = panel.querySelector(".ci-ai-prompt-text");
    const promptStatus = panel.querySelector(".ci-ai-prompt-status");
    const task = panel.querySelector(".ci-ai-task select");
    const choices = Array.from(panel.querySelectorAll("[data-ai-method]"));
    const targets = Array.from(panel.querySelectorAll("[data-ai-target]"));
    const localNote = panel.querySelector(".ci-ai-local");
    const guide = panel.querySelector("[data-ai-guide]");
    const updateCheck = wireCheck(panel);
    const prompts = taskPrompts(context);

    function choose(key, scope) {
      const details = methods[key];
      method = key;
      target = scope;
      const local = preview && scope === "local";
      if (panel.hasAttribute("data-ai-page") && panel.dataset.aiSelectedTarget !== scope) {
        panel.dataset.aiSelectedTarget = scope;
        panel.dispatchEvent(new Event("ci:ai-target"));
      }
      choices.forEach(choice => choice.setAttribute("aria-pressed", String(choice.dataset.aiMethod === key)));
      targets.forEach(choice => choice.setAttribute("aria-pressed", String(choice.dataset.aiTarget === scope)));
      endpoint.textContent = (local ? location.origin : production) + details.path;
      copyEndpoint.querySelector("span").textContent = details.label;
      panel.querySelector(".ci-ai-instruction").textContent = local && key === "mcp"
        ? "Add this MCP server in an AI tool on this computer. Choose Streamable HTTP and no authentication."
        : details.instruction;
      copyStatus.textContent = "";
      updateCheck(key, local);
      if (localNote) {
        localNote.textContent = !local ? "Use this URL with an AI tool that cannot reach your local preview." : key === "mcp"
          ? "Use a client on this computer. Hosted AI tools cannot reach localhost."
          : "This local copy of the schema points to the public catalogue.";
      }
      updateGuide();
    }

    function updateGuide() {
      if (!guide) return;
      const params = new URLSearchParams();
      if (method === "openapi") params.set("method", method);
      if (preview && target === "public") params.set("target", target);
      if (context.title) {
        params.set("source", context.title);
        if (context.provider) params.set("provider", context.provider);
        if (context.id) params.set("id", context.id);
        if (task.value !== "discover") params.set("task", task.value);
      }
      guide.href = "/agents" + (params.size ? "?" + params : "") + (context.title ? "" : "#connect");
    }

    choices.forEach(choice => choice.addEventListener("click", () => choose(choice.dataset.aiMethod, target)));
    targets.forEach(choice => choice.addEventListener("click", () => choose(method, choice.dataset.aiTarget)));
    copyEndpoint.addEventListener("click", () => copy(endpoint, copyStatus, methods[method].copied));
    if (Object.hasOwn(prompts, context.task)) task.value = context.task;
    function showPrompt() {
      promptText.textContent = prompts[task.value];
      promptStatus.textContent = "";
    }
    task.addEventListener("change", () => {
      showPrompt();
      updateGuide();
    });
    showPrompt();
    panel.querySelector(".ci-ai-copy-prompt").addEventListener("click", () => copy(promptText, promptStatus, "Prompt copied."));
    panel.querySelector(".ci-ai-close")?.addEventListener("click", onClose);
    guide?.addEventListener("click", event => event.stopPropagation());
    choose(method, target);
    return () => updateCheck(undefined, false);
  }

  const page = document.querySelector("[data-ai-page]");
  if (page) {
    const params = new URLSearchParams(location.search);
    const title = field(params.get("source"), 260);
    render(page, {
      title, provider: field(params.get("provider"), 160), id: field(params.get("id"), 200), task: params.get("task"),
    }, {
      direct: Boolean(title),
      method: params.get("method") === "openapi" ? "openapi" : "mcp",
      target: preview && params.get("target") !== "public" ? "local" : "public",
    });
  }

  if (!window.HTMLDialogElement?.prototype.showModal) return;
  const dialog = document.createElement("dialog");
  dialog.className = "ci-ai-dialog";
  dialog.setAttribute("aria-labelledby", "ci-ai-dialog-title");
  const panel = document.createElement("div");
  panel.className = "ci-ai-panel";
  dialog.append(panel);
  document.body.append(dialog);
  let opener;
  let cancelCheck;

  function close() {
    if (dialog.open) dialog.close();
  }
  dialog.addEventListener("close", () => {
    if (dialog.open) return;
    cancelCheck?.();
    panel.replaceChildren();
    opener?.focus({preventScroll: true});
    opener = null;
  });
  dialog.addEventListener("click", event => {
    if (event.target !== dialog) return;
    const {left, right, top, bottom} = dialog.getBoundingClientRect();
    if (event.clientX < left || event.clientX > right || event.clientY < top || event.clientY > bottom) close();
  });
  window.addEventListener("hashchange", close);
  window.addEventListener("popstate", close);
  document.addEventListener("click", event => {
    const trigger = event.target.closest("[data-connect-ai], [data-use-ai]");
    if (!trigger || event.defaultPrevented || event.button !== 0 || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
    if (dialog.open) return;
    event.preventDefault();
    opener = trigger;
    cancelCheck = render(panel, contextFor(trigger), {dialog: true, onClose: close, direct: trigger.hasAttribute("data-use-ai")});
    panel.querySelector("#ci-ai-title").id = "ci-ai-dialog-title";
    dialog.showModal();
    dialog.scrollTop = 0;
  });
})();
