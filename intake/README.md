# Common Indices catalog review

[Search results](screenshots/Recovered-results.png) · [Mobile view](screenshots/Recovered-mobile.png) · [Listing index](listings.csv) · [65 supplemental sources](supplement.json) · [Growth measurement](#growth-measurement)

The branch combines the [hosted reliability update](https://github.com/priyamsameer95-sys/WORK/commit/b51b334646708b72c563842f0a36e4f7f351cca7) with [public analytics changes](https://github.com/priyamsameer95-sys/WORK/commit/83384ec33e2c37ef271557d0149d4f6bdf9143ff). The review adds **1,234 API listings and 384 datasets** to a separate search view. It keeps the public catalog, homepage, sitemaps and report-only security policy unchanged. Production analytics stay disabled on previews.

![Exchange-rate series, chart and table controls, two uses and provider links](screenshots/Recovered-example.png)

## What changed

The Global API file repeats 2,000 entries in rows 569–2,568 of the Reddit inventory, counting data rows from 1. We matched the shared values and retained both row numbers. We checked normalized URLs, publisher and resource IDs, aliases and the [pinned catalog](https://commonindices.com/catalog/index.json) of 11,865 APIs and 1,012,229 datasets. A shared documentation page alone is insufficient to identify a duplicate.

| Disposition after merging the two files | Rows |
| --- | ---: |
| First review | 1,322 |
| Added after checking the 1,157 held rows again | 296 |
| Still held for insufficient evidence, identity or access issues | 861 |
| Already on Common Indices | 40 |
| Repeats within the remaining inventory | 49 |
| Total distinct input rows after cross-file overlap | 2,568 |

The second review added 257 APIs and 39 datasets. Where a submitted endpoint failed, the listing identifies the actual resource we checked. That can be a publisher's map catalog or a data table. The evidence applies only to that resource.

Each listing has a stable ID, publisher, geography, topic, format, use cases, example request or file instructions, fields, access and rights guidance, documentation and dated evidence. Verification dates and data periods are separate. Check scope before reuse.

* **1,347 charts** use values from the cited sources, with 1,173 bar charts and 174 line charts. Readers can switch to table view. The other 271 listings show field, product or identifier relationships.
* **1,186** checks cover catalog metadata only. A count of available tables describes the catalog. Treating it as a measurement of the underlying subject would be misleading. Provider-specific documentation and general protocol references serve different purposes.
* Unconfirmed prices, rate limits and permissions remain qualified. A public response does not establish redistribution rights. The 36 legacy HTTP endpoints carry warnings. Never submit credentials to these routes.

### Supplemental review

The documentation handoff supplied 56 registry entries with reported documentation and terms plus nine provider documentation reviews. Their [source IDs, URLs, review notes and potential matches](supplement.json) form a separate queue. The published catalog had four exact matches, four probable service aliases and five related entries. Malaysia's catalog API, ArgentinaDatos, OpenPLZ and API Colombia also overlap with records in this preview. These rows contribute **zero** to the headline count. The larger inventory includes overlapping directories, endpoints and verification candidates. Adding those totals would inflate catalog coverage.

For each additional source, confirm the publisher, canonical ID, applicable terms, field meanings and units, update schedule and time coverage, pricing, authentication and limits. Test the specific endpoint, retain dated evidence, and choose an example that supports both use cases. Keep incomplete records out of public discovery.

## Review locally or on the GitHub branch

With Python 3.12 and the project dependencies installed, build the base site once, then start the local server.

```sh
python3.12 -B publish.py
python3.12 -B preview_intake.py --port 8796
python3.12 -B -m unittest test_intake test_growth_report
```

Run tests in a second terminal. Open [the 296 recovered listings](http://127.0.0.1:8796/#q=recovered+sources) or [all 1,618](http://127.0.0.1:8796/#q=new+sources). Compare, Cite and Share link work in the review. Use the original publisher citation until the proposed Common Indices URL is public.

Only the Vercel preview build of this branch exports the interactive review at `/intake/preview.html#q=recovered+sources`. The preview pages use noindex and exclude the site's analytics script. No review data are included in public search API results. The local reviewer's copy also contains an ignored disposition file for the held and duplicate rows. It stays outside GitHub and the hosted preview.

The search preview reads the bundled `catalog.json.gz`. Rebuilding the source snapshot with `python3.12 -B intake/prepare.py ../../work --downloads ~/Downloads` requires the original CSVs and private dated assessments under civic, dedup, global, malaysia and pass2. Those materials are unnecessary for viewing or testing the branch.

## Growth measurement

[The weekly report](../growth_report.py) compares two completed Monday–Sunday UTC weeks and emits Markdown or JSON. Keep exports outside Git. Use weekly distinct visitors from production analytics with bots, internal users and preview traffic excluded. Preserve the same definitions and collection coverage each week.

| Question | Evidence |
| --- | --- |
| Do people find something useful? | Count unique human visitors, users taking a meaningful action, returning users, searches followed by a listing open, and outbound publisher actions. Track activation as users taking an action divided by measured visitors. |
| Can crawlers discover the catalog? | Report CDN requests by declared bot, successes and errors separately. User agents are self-reported. Use one complete unfiltered export for both weeks. |
| Are chats driving visits? | Attribute sessions via recognized AI referrers. Count confirmed chat starts only with a direct, deduplicated first-party event. Third-party conversations are unobservable from site traffic. |
| Is coverage bringing readers? | Track referral sessions, share-button clicks and independently verified editorial mentions. A click alone cannot establish that someone published a link. |

The interface exposes nine allowlisted action names via `data-ci-action` for a single production analytics integration. It adds no tracker. Count source and documentation opens, citation and request copies, and metadata downloads as meaningful actions. Keep chart/table toggles and share clicks separate. Never send queries, copied values, inputs, signed-in activity or private URLs.

```sh
python3.12 -B growth_report.py --week 2026-12-21 --metrics ../weekly.csv --cdn ../requests.jsonl
```

See the reporter for aggregate column names. Use `--complete-cdn` only for full coverage of both weeks. Missing values remain unknown. Percentage changes require a positive baseline. Review periods with missing telemetry before making growth claims.

## Production plan

1. Check the Linux build, both homepage script allowlists, the branch preview, and the separate analytics release. Reconcile the current main branch before promotion. The review branch includes analytics commit `83384ec` so it can be tested together without requiring a second tracker.
2. Start with listings that have direct publisher evidence, a clear access path and confirmed rights. Build them into the pinned catalog, regenerate public search, record pages, structured metadata, sitemaps and feeds, then verify canonical and share links.
3. After release approval, smoke-test the public search, API, citations and mobile chart view. Retain the previous release for rollback if lookup errors, duplicate pages or broken sources appear.
4. Compare complete weekly periods. For outreach, lead with a reproducible chart, date, publisher credit and source link. Measure resulting visits and return usage separately from crawler traffic.

## Attribution

The December 28, 2026 UTC checks adapt discovery metadata from the [Dateno portal registry](https://github.com/datenoio/dataportals-registry) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The registry license covers discovery metadata. Individual publishers set their own terms. Reference material includes [ArcGIS REST](https://developers.arcgis.com/rest/services-reference/enterprise/catalog/), [ArcGIS search](https://developers.arcgis.com/rest/users-groups-and-items/search/), [CKAN](https://docs.ckan.org/en/latest/api/), [Socrata Discovery](https://dev.socrata.com/docs/other/discovery), [SDMX structures](https://docs.sdmx.org/latest/rest_api/structures/) and [Malaysia’s catalogue API](https://developer.data.gov.my/static-api/data-catalogue).
