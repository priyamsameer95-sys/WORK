# Day 1 • Search visibility and catalogue access

**CI-PRD-D01 v2 · 1 January 2027 · Engineering / SEO · P0**

Scope covers a private audit, an isolated preview and independent route repairs. The preview cannot authorize a release. The public site, record feeds, on-site search and MCP must continue to expose the same published records even when a web page is excluded from search results.

## Requirements and decisions

| ID | Requirement | Acceptance |
| --- | --- | --- |
| D1-01 | The release owner verifies the Domain property at the active DNS provider and collects Page Indexing, Performance pages and queries, Crawl Stats and submitted sitemaps. | Retain property, filters, reporting dates, capture time and file hashes in restricted storage. Account for duplicate exports and limited tables. A prefix export cannot replace a pending Domain report. |
| D1-02 | The data owner scores all active feed identities against a fixed timestamp. | Exact counts by kind, no duplicate IDs, one canonical owner per record, no lost featured owners, complete feed ↔ XML coverage. Repeated identical inputs must produce identical decisions. |
| D1-03 | The serving layer renders policy in the first response. | Compare raw GET and HEAD, exact canonical and robots tags, accessible provider links and unmodified machine payloads. Test the actual serving path, including caches. |
| D1-04 | The release owner generates validated, dated XML for approved owners. | One flat master. No stubs, unvalidated dates, redirects, duplicates or inaccessible pages. Verify each target and the response at the serving edge. Record Google’s processing result separately. |
| D1-05 | Product access and recovery are release gates. | Preserve discovery, stable IDs, prior exclusions, reviewed pages and all known traffic. Rehearse rollback and prove cache recovery before activation. |

The release source is the Python publisher and the **published feed**. Do not apply speculative SQL migrations to a serving database. Use the same corrected inputs as the release. The audit keeps a separate SQLite file outside the checkout. No scoring or provider requests occur during page delivery.

## Run a private audit

Use Python 3.12 with the project requirements. Create the private directory outside the checkout and all web roots. The following shell block assumes the release inputs have already been frozen. Set PRIVATE to a new restricted absolute working directory and AS_OF to the evidence cutoff including a UTC offset. Place the Search Console Pages CSV there as pages.csv. Retain historical exports separately and add one --pages argument per overlapping window when available.

~~~sh
set -eu
umask 077
: "${PRIVATE:?Set an absolute path outside the public checkout}"
: "${AS_OF:?Set an ISO timestamp with timezone}"
python3 -m pip install -r requirements.txt -r requirements-indexation.txt
npm ci --ignore-scripts --no-audit --no-fund
python3 -B -m unittest test_index_policy test_index_delivery test_index_static \
  test_index_sitemaps test_index_audit test_index_server test_search_aliases
python3 -B publish.py
python3 -B audit_crawl_delivery.py
python3 -B index_preview.py --dist dist --sitemaps dist --static dist \
  --work "$PRIVATE/run" --core docs/index-core.txt --pages "$PRIVATE/pages.csv" \
  --as-of "$AS_OF"
python3 -B index_server.py --dist dist --candidate "$PRIVATE/run/preview" --port 8781
~~~

For a read-only comparison to a captured release, supply the captured feed root as --dist, the matching static tree as --static and the original XML directory as --sitemaps. Each tree must represent the same release. Use its matched catalog_runtime/catalog.pack next to the static directory for the server. A local rebuild does not by itself prove deployed asset parity or supply historical revision dates. The server binds only to 127.0.0.1. Stop it to leave the local review. It serves no private reports.

The committed core list is the existing public editorial inventory for **preview**. Reconcile it against each release. Do not add unpublished pilots, restricted paths or new hubs on the strength of a score. Back up an existing run and start a new directory for any changed input. A failed batch resumes at a verified part boundary. Completed exports cannot be overwritten.

## Score and protect

| Points | Qualification |
| --- | --- |
| 25 | Public provider HTTP(S) URL passing syntax and safety checks. Do not infer health from URL shape. |
| 25 | At least 120 meaningful characters after markup, repeated title, placeholders and known shared API text are removed. |
| 20 | Explicit provider access requirement, including a confirmed open access policy. Free catalogue use alone is insufficient. |
| 15 | Publisher plus a real topic, country or temporal facet. |
| 15 | Featured or reviewed, or a successful fresh check of this resource. Award once. |

1. Compute raw Tier 2 at 70 points or featured/reviewed membership. All other active records are raw Tier 3. Core pages remain separate.
2. Require provider, description, explicit access and acceptable evidence for new publication. Evidence can be a qualifying editorial note or a recent bound check under the existing health window. Expected authentication can support gated access only with explicit matching evidence. An unrelated URL, stale result or access error alone cannot verify a listing.
3. Hold conflicting records at their previous policy. A proposed match on title and source within a kind needs edition, geography and endpoint review. Never automatically merge two providers or remove a stable ID.
4. Map proven record aliases to the canonical owner, preserving case. Take the maximum click count across overlapping exports for protection only. Any observed click protects against automatic demotion. Prioritize owners with at least five. Resolve unmatched clicks manually. Missing data never proves zero demand.
5. The full simulated noindex set is an impact estimate. No URL in it is approved by default. Review high-impression pages, historical owners and coverage gaps before selecting a cohort.

## Route contract

| Request | Expected behavior |
| --- | --- |
| Approved core or record | 200, one absolute self-canonical, meta index, follow, max-snippet:-1 and X-Robots-Tag index, follow. |
| Effective stub | Retain useful 200 HTML and safe provider access. One self-canonical and noindex, follow in both meta and header. Do not disallow the route in robots.txt. No Dataset or WebAPI entity claim on the stub. |
| Held or protected | Keep the control response until the exception has a reason, owner, evidence and review date. |
| Legacy links | /sources permanently redirects to /directory/sources. /search/all, /search/apis and /search/datasets redirect a validated q to the homepage fragment. Reject unsupported state, ambiguous parameters and unsafe values. Preserve the homepage’s independent policy. |
| Aliases, paging and errors | Keep case-sensitive keys, meaningful pagination and existing aliases. Unrecognized IDs stay 404. A missing required preview asset must stop delivery or return a non-cacheable error. Never redirect an unknown ID to the homepage. |
| Machine interfaces | Compare API and MCP reads against control, including existing JSON-specific response headers. Skip feedback writes and external probes. |

The local-only enrichment button issues a same-origin POST for an existing preview stub. A private SQLite queue stores the kind, ID and timestamp once. The proposed local ceiling is 20 distinct flags per minute. Use separate durable shared storage and abuse controls before offering this publicly. Missing storage must produce an explicit error.

## Private outputs and release gates

- report.json records coverage, decisions, XML validation, the immutable runtime digest and the production hold. tiers.csv summarizes score and tier. url_changes.csv contains the complete record decisions. An empty clicks field means unobserved.
- review_queue.csv orders holds and clicked records for review. core_review.csv, duplicate_review.csv and missing_traffic_owners.csv retain the other decisions and exceptions. Keep every export, query and traffic count private.
- index-policy.sqlite contains only identity, owner, proposed action and release metadata. The server checks the catalogue, policy and runtime. CI_INDEX_PREVIEW is ignored in production. The normal publisher does not activate this artifact.
- The strict generator requires three families, core, featured and apis-verified. Each URL gets one owner. Validate with local 0.9 XSDs. Enforce at most 25,000 URLs and 10,000,000 uncompressed bytes per file. Enable flat numbered shards only after reviewing overflow. A review-only map may lack a family or revision dates. Never submit it.
- Preserve meaningful lastmod values from a trusted revision ledger. Do not stamp a full rebuild with today’s date. Keep old paths available across master-cache lifetimes and direct submissions. Publish new children ahead of the master and retire obsolete submissions only after successful processing.

## Restoring the published site

The January 1 site was built outside the Git branch. The publisher now rebuilds the home, browse and record views from the catalogue and public presentation files. The public HTML and scripts provided the reference for this reconstruction. They cannot establish that the original local source, every record or the ranking configuration has been recovered.

The current site redirects `/directory` to `/`. Keep that redirect out of the page sitemap. The two examples on `/agents` use `/api/v1/records/api_water-001` and `/api/v1/records/ds_22843f395ee050e846f6f8fb`. Check both IDs through the public route and MCP. Source health reflects stored observations. Looking up a record never contacts the provider.

Run `python -B -m unittest test_home_edition test_platform_edition test_record_edition test_search_evidence test_compact_records` after building. For the hosted preview, verify the home page with its own topic data, check the script policy, follow a search result through to a source, and compare the sitemap and record feeds with the release. This restoration leaves the experimental index policy disabled.

## Before any production change

Run the repository regression workflow on both revisions, including browser checks and the actual production search build. For the offline test suite only, run `python3 -B stage_index_checks.py` on a disposable non-Atlas build immediately after publishing locally. It uses real local search results and the same startup script as the hosted build. Keep this test fixture separate from the captured release and from any deployment. It tests the existing script policy without changing the approved hashes. It cannot establish Atlas ranking parity.

Confirm deployment identity and budget, recheck robots availability and compare HTML, headers, canonical owners and all XML targets. Require ten approved core pages, twenty approved Tier 2 owners, fifteen effective stubs and five genuine HTTP filter pages under the original test. Redirects, held owners and fragment states are separate evidence. If the product has no server filters, record a revised test contract before sign-off.

After evidence review, start with at most 100 explicitly approved low-risk URLs across both record kinds. Keep every other current sitemap entry and directive unchanged. Check every affected URL and every known clicked owner. Do not switch to the full preview sitemap. Pause on any erroneous noindex, identity drift, increased failures, broken discovery or mismatched sitemap. Confirm a day of stable operation before reviewing a larger cohort.

Restore the prior matched build, XML, runtime, crawler policy and headers together. Refresh affected cache entries at confirmed layers. Recheck the homepage, a core page, clicked and unclicked records, a redirect, robots, maps and an agent read from outside. Measure actual recovery. A local timer does not demonstrate edge recovery. Only after the final production switch, submit the master and inspect two URLs per tier. Track current delivery separately from later indexing, clicks and qualified handoffs at 1, 7, 14 and 28 days.

References include [Google’s noindex guidance](https://developers.google.com/search/docs/crawling-indexing/block-indexing), [canonical signals](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls), [sitemap guidance](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap) and [URL Inspection](https://support.google.com/webmasters/answer/9012289).
