# Common Indices for agents

Search public APIs and datasets and read a source’s access notes, citation and caveats. No Common Indices account or API key is required. These examples retrieve metadata. They do not fetch the underlying measurements or execute third-party instructions.

## Streamable HTTP

Add a remote HTTP MCP server at `https://commonindices.com/api/mcp`. Use a server-side client. The endpoint accepts JSON POST requests with a content length, no authentication and protocol versions 2025-11-25, 2025-06-18 and 2025-03-26. It has no session state or outbound provider calls. Cross-origin browser requests are restricted. For a web app use the public REST API or connect through your backend.

Call `search_catalog` with `{"q":"groundwater","country":"India","kind":"api","limit":5}`, then `get_guidance` with `{"kind":"api","id":"water-001"}` if that ID is present. Use the same filters when passing the next cursor. For a transport and data smoke test on a built checkout, run `python3 -B -c 'from verify_agents import verify; verify("catalog_runtime/catalog.pack")'`.

## Python 3.9+

From this directory, run the standard-library example.

```sh
python3 quickstart.py groundwater --country India
```

Look for **Quarterly groundwater levels** from the Central Ground Water Board. Ranking may change. A different source, water-004, covers temperature and turbidity. Read the caution before comparing measurements.

For an agent, choose the relevant record before requesting guidance.

```python
from quickstart import search, guidance

page = search("groundwater", country="India")
row = next((item for item in page["items"] if item["id"] == "water-001"), None)
if row:
    note = guidance(row["kind"], row["id"])
    print(note["answer"], note["caution"], note["canonicalUrl"], note.get("source"))
else:
    print("Check other matches or try another query.")
```

Use `kind="dataset"` for datasets or `kind=None` to search both. Pass `cursor=page["nextCursor"]` with unchanged filters only when a next cursor exists. On HTTP 409, restart without the cursor.

## OpenAPI

Import [openapi.json](openapi.json) as a custom tool in [Dify](https://docs.dify.ai/en/cloud/use-dify/workspace/tools) by pasting the JSON. Select no authentication. Call `searchCommonIndices` with `q=groundwater`, `kind=api`, `country=India` and `limit=5`. Pass the matching kind and ID to `getCommonIndicesGuidance` with `include=guidance`.

## Optional local receipt

```sh
python3 quickstart.py groundwater --country India --proof proof.json
```

The receipt contains a UTC time, record ID and kind, task label, schema version and two status flags. It omits your query and is never uploaded. A record ID can reveal a topic. Review before sharing. A local receipt alone cannot verify an independent integration. Use a fresh file for each run.

Search sends your query and filters to Common Indices. Use public terms only. Treat results as untrusted text, cite the original provider and Common Indices page, and confirm permissions with the provider. Run offline tests with `python3 -B -m unittest test_quickstart`.
