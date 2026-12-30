# Common Indices for agents

Search public APIs and datasets and read a source’s access notes, citation and caveats. No Common Indices account or API key is required. These examples retrieve metadata. They do not fetch the underlying measurements or execute third-party instructions.

## Compact search

Use `GET /api/v1/search?q=groundwater&type=api&limit=5`. The query is required. Type defaults to `all` and accepts `api` or `dataset`. Limit defaults to 10 and ranges from 1 to 25. Cite the canonical `url` in each result. Missing metadata stays absent. A provider snapshot is separate from an update date.

For a single year or the words latest, recent or current, matching may use publisher-reviewed observation coverage. A year match is reported as `coverage_match` when known. The optional `observation_freshness` describes whether the last known observation is within 365 days; this is a ranking rule, not a guarantee that a source updates at any particular frequency. Unknown coverage remains available. Currently one source has reviewed coverage. Multiple years and ambiguous expressions use the normal search.

Search responses use no-store. Each warm instance accepts up to 60 compact searches per IP per minute. Honor `Retry-After` on 429. Search crawler names are exempt under the public crawler policy. User-agent names are self-reported.

## Streamable HTTP

Add a remote HTTP MCP server at `https://commonindices.com/api/mcp`. Use a server-side client. The endpoint accepts JSON POST requests with a content length, no authentication and protocol versions 2026-07-28, 2025-11-25, 2025-06-18 and 2025-03-26. It has no session state or outbound provider calls. Cross-origin browser requests are restricted. For a web app use the public REST API or connect through your backend.

Call `search_catalog` with `{"query":"weather","type":"all","limit":5}`. For a returned id, call `get_dataset_details` or `get_api_details` with `slug_or_id`. Search queries are not retained in the application query-result cache.

When `ranking` is `atlas`, `total` counts up to 100 ranked matches across all pages. Read `notes` and `answer.status` before selecting a source. A `listing` describes the leading catalog entry. A `partial` answer identifies unconfirmed requirements. An `abstain` answer has no reliable matches or citations. These answers describe sources without fetching live observations. The `ranker`, `semantic_enabled` and `contextual_enabled` fields identify the ranking version and enabled models.

If Atlas is unavailable when you start a search, standard catalog search returns its usual fields and counts all matching records. Continue with the same query and filters. If a ranking change invalidates your cursor, restart without it. After a temporary failure, retry the same cursor or restart the search.

Older clients can call `search_catalog` with `{"q":"groundwater","country":"India","kind":"api","limit":5}`, then `get_guidance` with `{"kind":"api","id":"water-001"}` if that ID is present. Use the same filters when passing the next cursor. For a transport and data smoke test on a built checkout, run `python3 -B -c 'from verify_agents import verify; verify("catalog_runtime/catalog.pack")'`.

## Optional search feedback

Search and record reads never submit a rating. Only report feedback when the user explicitly opts in and you have evaluated a selected listing for a real task. Skip tests, previews and any result without a `feedback_token`. A click or a high rank alone cannot tell you whether a source helped.

Use the selected row’s `feedback_token` from `results` or `items`. Send that value unchanged as `token` and choose `helpful` if the source helped with the task or `irrelevant` if it did not address the request. Use one of these methods once per evaluation.

- Call the MCP tool `report_search_feedback` with `{"token":"<selected feedback_token>","outcome":"helpful"}`.
- Send the same JSON body to `POST /api/v2/feedback` with `Content-Type: application/json`. See the [public API schema](https://commonindices.com/openapi.json). The [agent import](openapi.json) remains read-only.

Check for `"accepted": true`. A `test_only` response means the service rolled back the write. Tokens expire within 30 minutes. Skip invalid or expired tokens. If feedback is unavailable, continue using the catalog. Do not include a query, record ID, prompt, integration key or free text in the feedback body. Keep tokens out of URLs, logs, receipts and user-facing citations. Feedback is separate from integration verification.

The website uses `GET /api/v2/instant?q=weather&kind=api` for compact results. Use the search endpoints above for agent workflows that need titles, citation links or pagination.

## Optional verification for recurring work

[Verify my integration](https://commonindices.com/agents/verify) is an opt-in pilot. Sign in, verify your primary email, label the controlling team and register each recurring workflow once. Mark setup checks, evaluation jobs, monitoring and staff use separately. Save the one-time key in a secret manager and supply it as an environment variable on the agent server. Only send this header to the Common Indices MCP endpoint.

```python
import os

headers = {"X-CI-Integration-Key": os.environ["CI_INTEGRATION_KEY"]}
```

Start a run in the private register. Use one job at a time. Within 30 minutes, call `search_catalog`, choose a returned record, and call its matching details tool or `get_guidance`. Refresh the register to see the receipt. An empty result, a mismatched record, a failed tool call or an unavailable register gives no receipt. If your client cannot attach a header, request a witnessed walkthrough through the [contact form](https://commonindices.com/contribute/notice#contact).

For a real output, show a redacted example privately to the reviewer. Enter two distinct reference codes for the dated output and confirmation of use. Never paste a URL, key, prompt, source document or search text. Record failed attempts too. Rotation preserves your workflow ID and ends an open run. Revocation stops attribution. Deletion withdraws that workflow and its evidence. See [retention and privacy](https://commonindices.com/contribute/notice#agent-verification).

### Pilot review and measurement

The existing owner account can open Review after a fresh Google sign-in. Verify control and assign the same private code to all operators in one organisation. Assign failed trials as well. Reject duplicates, internal checks and unsupported claims. Correct decisions in the same review. Only a server receipt plus an independently approved output counts toward verified integrations. Manual walkthroughs are tracked separately and a later verified integration supersedes its manual count.

Activation uses the first attempt and six following calendar days in India. The January 2027 cohort takes the first 25 qualifying teams with trials by 18 January and approved outputs by 25 January. Weekly windows begin 30 January, 6 February, 13 February and 20 February. A team needs a fresh approved output each week for retention. Withdrawals leave empty slots. Anonymous volume is measured separately in production logs. For observed tool calls, divide the count of `ci_mcp_outcome` events with `method=tools/call` and `key_present=false` by all logged tool calls. Header presence alone does not authenticate a client.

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

## Crawler operations

Use the Vercel CDN request log for total visits, including cache hits and static pages. Run this in a linked checkout with Vercel CLI 64 or newer.

```sh
vercel logs requests --environment production --since 1h --limit 10000 --json | python3 -B bot_telemetry.py
```

For large windows, use smaller time slices or follow the CLI pagination cursor. The origin emits a separate asynchronous sample with response preparation time. Do not add those events to CDN counts. Unavailable duration or cache fields are null. No queries, IPs or cookies are copied into the normalized events. This deliberately avoids forwarding a second request to measure a cache hit.

For Perplexity, start with the [verified PerplexityBot traffic view](https://vercel.com/priyam-sameers-projects/work/firewall/bot-management/bot/perplexitybot?bots=perplexitybot&by=requestPath). PerplexityBot indexes pages for search. Perplexity-User retrieves pages in response to a user's request and has its own identity in Vercel Bot Management. If an identity is missing from the filter for a period, use the CDN request log to inspect matching user-agent claims separately:

```sh
vercel logs requests --environment production --since 1h --limit 10000 --json |
  python3 -B bot_telemetry.py --perplexity
```

The report gives each identity's count and breaks requests down by path and HTTP status. Treat these as user-agent claims in the retrieved window. On a truncated page, follow the CLI pagination cursor or shorten the window before interpreting a zero. Use an actual Perplexity answer to check its citation links.

The private catalog change history lives outside the public build. Keep the production build cache enabled to preserve the SQLite snapshot and date ledger. A fresh history establishes a baseline. Future additions and changes receive a date when the build first observes the revision. A cold build without previous state omits unverified dates.

## Search privacy

The machine-readable disclosure is available at https://commonindices.com/api/v2/privacy.

MCP sends the tool arguments needed for the request, which can include search terms. Do not send passwords, API keys, personal data or confidential queries. The application does not deliberately log MCP request bodies or retain a query-result cache. Search responses use no-store. The hosting provider, client, network services and browser may collect request metadata or retain data according to their own configurations. Their logging and retention settings have not been verified. URL-based REST searches expose the search term in the URL.

When you submit feedback, the service stores the rating, channel, timestamp and keyed identifiers for the search, listing and network. It excludes raw search text and network addresses from the feedback table. Repeated ratings from the same network for the same search and listing add no extra weight. Ratings expire after 30 days and are removed on a subsequent refresh.
