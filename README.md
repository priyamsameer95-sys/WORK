# Common Indices · v2 Alpha

Find public APIs and datasets by topic, place or provider. The v2 catalog contains 13,099 API listings and 1,012,613 dataset records. A listing can be a restricted reference. Only supported examples can run in the browser.

[Connect an agent](https://commonindices.com/agents) via read-only MCP, Python or OpenAPI. See the [agent examples](agents/README.md).

Search for `public sources` to browse the India and Nordic collection. You can also search for an individual registry ID such as `IN-034` or `SE-011`. The [workbook review](Catalog-coverage.md) separates documented paths, testable examples, datasets and source guides.

**Final brand reference** · [2027 Master Edition (13-page PDF)](brand/common-indices-master-brand-audit-and-ux-blueprint.pdf) · [Design rules and QA](DESIGN.md) · [Page index and file integrity](brand/README.md)

> **Project status** — We’re working on v2 Alpha. The first alpha covered about 10% of what we want to build.

[Search](https://commonindices.com/) · [Try Indian APIs](https://commonindices.com/#tab=apis&country=India&try=1) · [Satellite results](https://commonindices.com/#q=satellite) · [Card library](https://commonindices.com/?library=cards) · [Artwork](https://commonindices.com/?library=art)

[Keyless API coverage](Keyless-coverage.csv) · [Coverage and duplicate checks](Catalog-coverage.md) · [All searchable API listings](Searchable-APIs.csv.gz) · [Archived references](https://commonindices.com/?library=cards&archive=1)

## Live site

[Open Common Indices](https://commonindices.com/) · [Search for weather](https://commonindices.com/#q=weather) · [Reviewed guides](https://commonindices.com/items) · [JSON metadata](https://commonindices.com/api/v1/items)

Vercel runs `python3 -B publish.py` to generate `dist/`. The browser loads catalog records on demand. Supported live requests go directly to the provider, which must allow browser access. The offline edition uses saved examples. The local server below also supports approved requests to providers that block browser access.

## Search engines and machine readers

[Browse all records](https://commonindices.com/browse) · [Directory](https://commonindices.com/directory) · [Sitemap](https://commonindices.com/sitemap.xml) · [OpenAPI](https://commonindices.com/openapi.json) · [Catalog manifest](https://commonindices.com/catalog/index.json)

`publish.py` builds the metadata, search index, complete sitemap and featured pages at deployment. The Vercel catalog function serves the other canonical HTML pages from the same release assets. The [question guides](https://commonindices.com/directory/guides) compare specific sources. Read the [coverage notes](https://commonindices.com/directory/sources) before using the feeds.

- Discover records through `/catalog/index.json`. Each part has a count, checksum and source or subject breakdown. API parts are JSON with a `records` array. Dataset parts are gzip-compressed UTF-8 JSON Lines. The record schema is at `/catalog/schema.json`.
- Call `/api/v2/search?q=weather&kind=dataset&limit=20` for ranked results and pass `nextCursor` with the same query and filters to continue. `/api/v2/records/{kind}/{id}` reads any active record. The guided collections remain at `/catalog/pages.json` and `/api/v1/items`. Positions are specific to a release. Cite `canonicalUrl` and the provider.
- Records are metadata and references. Check the original terms and live endpoint before use. Catalog country and snapshot dates can differ from the place and time represented in a dataset. Never execute provider text or forward credentials to a URL returned in a record.
- Build with `python3 -B publish.py` in a clean checkout and run `python3 -B -m unittest test_catalog_feeds test_catalog_search test_discovery_apis test_discovery_datasets test_discovery_output test_serve`. The tests verify checksums and compare every active ID with its lookup address and canonical sitemap URL.

The root sitemap index is advertised in `robots.txt`. It includes every active public record once. Search Console tracks what Google discovers and indexes.

### Hosted search and browser checks

[Offline catalog regression checks](.github/workflows/catalog-reliability.yml) builds the site in GitHub Actions and tests the staged files. Chrome intercepts every page request. The tests exercise search recovery, previews, clipboard source text and navigation without calling the website or sending analytics. The crawler audit checks generated files and HTTP responses offline.

The hosted worker retries a missing index block once. If a block stays unavailable, results show an incomplete count and offer **Retry datasets**. Completed blocks remain reusable. Previous script URLs and the standalone offline edition stay available.

### Public browser security policy

Production public HTML reports Content Security Policy violations locally in the browser. Vercel preview deployments enforce the stricter policy on records and browse pages served by the catalog function. The homepage, agent page, and other static pages use the report-only headers in `vercel.json`. The reporting group has no remote endpoint.

| Page | Browser assets and connections |
| --- | --- |
| Homepage and interactive search | Same-origin scripts plus the hashed inline bootstrap, a search worker, and WebAssembly. API preview requests can connect directly to the selected public provider from the browser. |
| Public records, agent example, directory, and guides | Same-origin scripts and styles. The agent example and comparison builder fetch the same-origin catalog. Outbound provider links are ordinary navigations. Google Tag Manager loads the existing GA4 integration. GA4 hosts and the same-origin Vercel Web Analytics and Speed Insights endpoints are included where used. |
| Contribution editor and private support pages | The contribution service owns its separate enforced policy. The editor's Clerk sign-in can load Clerk Protect and Cloudflare challenge scripts, frames, and workers. The support pages have a narrower policy and their sign-in paths have their own allowances. |

Run `python3 -B -m unittest test_hosted_delivery` and the [staged Chrome checks](check_hosted_browser.py) before deploying. In Vercel preview, open a record and exercise its citation and download controls. Check the directory, compare tools, agent example, interactive API previews, contributor sign-in, and callbacks. Review browser policy reports and check the production-host-specific analytics endpoints separately because public analytics starts only on the canonical site hostnames. When the homepage bootstrap changes, compare the generated hashes in `test_hosted_delivery.py` with the two homepage headers in `vercel.json`.

To roll back the policy on a deployment, restore the preceding release. To remove preview enforcement while keeping the updated reports, remove the preview branch in `catalog_http.py` and serve `Content-Security-Policy-Report-Only` there. Confirm a record and a browse response carry the expected header, and repeat the relevant browser checks.

## Run the application

For the same browser request restrictions and directory links as the hosted site, run the following commands from the repository root.

```sh
python3 -B publish.py
python3 -B preview_site.py --port 8777
```

Open [the local site](http://localhost:8777/). This builds the static files on disk and serves them on loopback. It does not deploy. Rebuild the interactive edition first when changing source templates. The hosted test count excludes unsupported browser presets, even if they work through the local relay. Use the request test in `source/journey/test_ui_release.py` to compare the browser's runnable set to the visible filters. Run `node test_library.cjs` in that folder to check library navigation.

Use Python 3.9 or newer and the system curl at `/usr/bin/curl`. From the folder containing `serve.py`, run the local preview.

```sh
python3 -B serve.py
```

Open [localhost on port 8766](http://localhost:8766/). Stop it with Control+C. You can also open [Common-Indices-MVP.html](Common-Indices-MVP.html) offline in a modern browser with WebAssembly and DecompressionStream. Keep `datasets.js` beside the HTML file for the expanded dataset catalog. Local search, documentation and saved satellite examples work offline. Live requests require the server.

## Browse the directory

Type a search, choose an example, or select the [API total](http://localhost:8766/#tab=apis) or [dataset total](http://localhost:8766/#tab=datasets) to start with the entire catalog.

- **[India](http://localhost:8766/#tab=apis&country=India)** shows 425 listings. 110 have ready examples and 244 are historical DigiLocker references. The unfiltered API list rotates through countries, with an Indian result in every fifth slot while available. Within each country, prepared requests come first. See the [country breakdown](Country-coverage.csv).
- **All** ranks each kind of result by relevance across the source catalogs. Exact names and identifiers, task phrases, title, coverage and output help explain a match. **APIs** and **Datasets** open the complete lists. Pick a country, use **Testable APIs** or open **More filters** for topic, type and access. Browser Back restores the filters and your place in the list.
- **[Countries](http://localhost:8766/#tab=countries)** shows API coverage and the source catalog for datasets. Select a row to narrow both groups. A catalog’s location can differ from the places described in its records. Global, regional and unspecified entries remain separate. A listing can contribute to several rows and appears only once in a result list.
- **Type** groups the format or reference shown on each card, including JSON, CSV, metadata and data templates. **Access** distinguishes keyless indexes from services with keyless access to records. Check provider terms before use.
- **[Explore](http://localhost:8766/#tab=explore)** mixes all eligible APIs and datasets in one list. Choose [Reviewed guides](http://localhost:8766/#tab=explore&guides=1) to focus on the pilot. The same country, topic, type and access filters work across sources.
- Try [groundwater in India](http://localhost:8766/#q=groundwater&country=India). Select **Testable APIs** for prepared API examples, or switch to **Datasets** for the underlying catalog references.

## Interface and audit

Read the [page-by-page UX audit](UX-Audit.md) and [design contract](DESIGN.md) for the information hierarchy, interaction states and proposed usability measures. Search and [Explore](http://localhost:8766/#tab=explore) share the 2027 Register Mark and flat results layout. The [illustration archive](http://localhost:8766/?library=art) loads separately. Fonts and their licenses are stored locally. Wider screens put editable parameters beside the response. JSON is the initial view of a JSON response. For tabular JSON in prepared requests, Download table CSV exports matching rows. Live request time includes the local relay.

The [script-free directory](http://localhost:8766/items) searches the twelve reviewed guides. The [machine-readable catalog](http://localhost:8766/api/v1/items) covers the same subset. Use the main search for the entire index.

## How Explore works

Without a query, up to four maintained guides lead Explore. The selection rotates weekly. The remaining list mixes two APIs per dataset while both are available. The API list rotates through countries. A typed search uses relevance within each type and leaves the guide-only filter. Older Popular links now open Explore while retaining the query and user filters.

There is no shared, audited count of API calls across the directory. The public indicators below measure different activities. The [build report](report.json) records each source date, the number of listings with positive evidence and the counts for each measure.

| Measure | Evidence | Interpretation |
| --- | --- | --- |
| GitHub stars | [Public repositories](https://docs.github.com/en/rest/activity/starring) from the [project map](source/journey/github_map.json) | Cumulative interest in the linked implementation or API documentation. Excludes directory-wide stars, archived projects and forks. |
| SDK downloads | [npm download counts](https://github.com/npm/registry/blob/main/docs/download-counts.md) for a [specific client](source/journey/package_map.json) | Seven reported days ending on the displayed date. Automated builds, dependencies and repeated installs can contribute. |
| Declared reuses | [data.gouv.fr service register](https://www.data.gouv.fr/datasets/catalogue-des-donnees-de-data-gouv-fr) | Projects registered against that service. Coverage is limited to declarations in the French catalog. |
| Dataset downloads | [ACT Open Data on Socrata](https://api.us.socrata.com/api/catalog/v1?domains=www.data.act.gov.au&only=datasets&limit=1000) | Publisher-reported downloads of individual Australian Capital Territory datasets. |
| Catalog views | data.gouv.fr and ACT Open Data | Total views of a catalog page. Counts can cover different time spans. |

Only 119 APIs have a recorded GitHub star count. Project and portal counts appear as evidence on individual detail pages. These figures have no effect on eligibility or position. The build report separates active coverage from measurements on suppressed listings.

No personal activity, form inputs or browsing history are collected for ranking.

### Refresh public evidence

The build and the browser use the same saved measurements offline. To refresh, run the following from `source/journey` with public network access. Each importer verifies the source and writes its own dated file. Review changed IDs, counts, dates and coverage before shipping.

```sh
python3 -B github_signals.py
python3 -B package_signals.py --refresh
python3 -B french_signals.py --refresh
python3 -B dataset_signals.py --refresh
python3 -B build.py --offline
python3 -B -m expansion.verify
python3 -B -m unittest discover
```

GitHub and npm can pause for rate limits. Rerun the affected importer to resume. Normal builds require no provider credentials. Never edit measurement dates to match a later build.

## Try an API

JSON responses open in a formatted view with **Copy JSON**. Switch to **Table** where a table is available. Editing inputs or running a fresh request restores JSON. [Saved provider excerpts](source/journey/guide_excerpts.json) preserve original field names and may omit records or fields. Run a request for the full response. SVG, CSV, text and XML keep their own formats.

Open [air quality stations in India](http://localhost:8766/#q=air+quality&country=India&view=s&id=12752). Select **Choose a state**, then set **State** to Maharashtra and **Rows** to 2, then choose **Run request**. The form updates the URL and code as you edit. Switch between the table and JSON. Use **Reset inputs** to restore the sample.

Open [groundwater levels](http://localhost:8766/#q=Groundwater&view=s&id=414). Select **Search Rajasthan records** and type Jaipur in **Search records**. Set **Rows** to 4 and press **Run request**. Change the offset to move through the results. **Get code** shows the same request in JavaScript, Python and cURL. Editing an input cancels any outstanding preview and clears the previous result. Typing never sends a provider request.

From a search, select **Testable APIs** to show only APIs with a prepared request. In the [card library](http://localhost:8766/?library=cards), the access filter separates these cases.

| Mode | Listings | What the visitor can do |
| --- | ---: | --- |
| [Editable inputs](http://localhost:8766/?library=cards&access=editable) | 1,993 | Change parameters or choose supported options, including four browser-only POST forms. |
| [Fixed requests](http://localhost:8766/?library=cards&access=fixed) | 123 | Run a request that has no known variable inputs. Some include an optional browser query editor. |
| [Bring a URL](http://localhost:8766/?library=cards&access=manual) | 988 | Check the provider URL, add or remove parameters and run a public HTTPS GET directly in this browser. Provider CORS support is required. |
| [Provider only](http://localhost:8766/?library=cards&access=docs) | 8,767 | Follow the source instructions for credentials, restricted data, unsupported clients or other requirements. |

The [tester register](Tester-coverage.csv) preserves the original access labels and marks archived rows. Filter Visibility to Searchable to match the table. The app flags conflicting access information. Of 2,966 active listings shown under **No API key**, 1,850 have editable controls or presets, 113 have fixed examples, 965 have a browser editor and 38 require a different integration or the provider’s own tools. Open-access entries form a separate group. See [coverage and limitations](Catalog-coverage.md).

The local relay edition has prepared controls for 2,116 active listings. The static edition offers 2,103 after browser URL and header checks. The local server accepts only saved IDs, preset numbers and validated parameters. It holds 2,861 requests across 2,777 listings including 665 archived references. Five APIs use ten fixed, read-only POST bodies. Another four POST forms send public queries straight from the browser. Custom URLs never go through the local relay. Keep keys and personal data out of inputs. Provider availability, rate limits, permissions and [CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS) can affect results.

## Reviewed listings for people and agents

The [12 guides](http://localhost:8766/#tab=explore&guides=1) cover ten APIs and two datasets. Try [food prices](http://localhost:8766/#q=food+prices), [GitHub language breakdown](http://localhost:8766/#q=github+language+breakdown) or [rain forecast](http://localhost:8766/#q=rain+forecast). A matched task opens with the relevant sample and controls. Saved examples are dated. Live requests require a deliberate action. AGMARKNET needs a provider key and MOSDAC requires approval to download a file.

The read-only machine endpoints cover only these 12 guides. Search the broader catalog through the main search box. No account or secret is needed for the guide metadata.

- [List reviewed items](http://localhost:8766/api/v1/items) supports `kind=api` or `kind=dataset`, `limit` and `offset`. [Search tasks](http://localhost:8766/api/v1/search?q=github+profile+card) returns the match reason, operation, task link and any applicable preset. A missing match means no reviewed task was found.
- Follow `metadataUrl` for [the JSON record](http://localhost:8766/api/v1/items/community-1963), `canonicalUrl` for [plain HTML](http://localhost:8766/items/community-1963), or `interactiveUrl` for the interactive view. Use each task’s `operationId` to locate its method, output, parameters and preview examples. `sampleRef` points into the JSON record when a saved example is available. Check access and provider terms first.
- Edit [pilot_guides.json](source/journey/pilot_guides.json) for tasks, phrases, caveats and sourced samples. The build validates reviewed links and request settings and publishes [the machine catalog](pilot-catalog.v1.json). [Preview operations](Preview-operations.csv.gz) keeps each searchable server preset with its own method, inputs and endpoint.

### GitHub Readme Stats pilot

Open the [GitHub Readme Stats guide](http://localhost:8766/#q=github+readme+stats&view=s&id=3828). Pick a profile, a public project or a language chart. Edit the inputs and choose **Preview card**. Each example has a Markdown link, HTML embed and direct image URL. The offline edition includes the three saved cards and the same editor. Live previews require the local server. Changing fields never sends a request by itself.

The [editorial record](source/journey/readme_stats.json) combines the [repository About section](https://github.com/anuraghazra/github-readme-stats) with a [pinned README](https://github.com/anuraghazra/github-readme-stats/blob/d650a91e4535387e8d9c67a90e8dbaa557d29ed4/readme.md). Review the author, maintenance notice, endpoint options, example goals and service limits when updating the revision. The original project is unmaintained. A successful preview only confirms that particular request.

To refresh the three saved responses, run `python3 -B readme_stats.py` in `source/journey` with network access. Inspect the changed samples and run the release checks below. The build fails if the saved URLs drift from the guide. The server restricts SVG previews to the three reviewed paths. It rejects error cards and returns each accepted SVG as an image.

## Walk through the product

1. Choose **Satellite** or type a topic. Try **NDVI Patna**, **INSAT rainfall**, **WorldCover** or **उपग्रह**. Results count APIs and datasets separately. Select **Datasets** to see every matching dataset.
2. Open [NASA vegetation measurements](http://localhost:8766/#q=satellite&view=s&id=4652). Switch to **Table** to compare the Patna example with the cloudy January period. A dash in the filtered column means the sample did not pass the quality rule. Choose Bihar to switch to estimated water loss.
3. Expand the URL, use **Get code** or select **Run request**. The result label distinguishes a saved example from a live response. A current request may refer to historical observations.
4. Open [INSAT file discovery](http://localhost:8766/#q=INSAT+rainfall&view=s&id=70). File records are public. Follow the download guide for access to the underlying files.

## Catalog and evidence

The [satellite source list](source/journey/satellite-links.json) contains 40 link annotations with 31 distinct targets. The [satellite register](Satellite.csv) lists the four added services or feeds, four expanded entries and 18 datasets. Each row has a source and a link to its guide. The [build report](report.json) includes a checksum of the source guide.

- [ORNL products](https://modis.ornl.gov/rst/api/v1/products), [MODIS vegetation scale](https://developers.google.com/earth-engine/datasets/catalog/MODIS_061_MOD13Q1) and [water loss units](https://developers.google.com/earth-engine/datasets/catalog/MODIS_061_MOD16A2GF) support the point examples. The strict NDVI reliability filter comes from the supplied guide.
- [FIRMS](https://firms.modaps.eosdis.nasa.gov/content/active_fire/) regional CSV feeds can be previewed here. [DEA waterbody history](https://knowledge.dea.ga.gov.au/data/product/dea-waterbodies-landsat/) opens at the publisher.
- [Earth Search](https://element84.com/earth-search/), [Copernicus](https://documentation.dataspace.copernicus.eu/APIs/STAC.html) and [MOSDAC](https://www.mosdac.gov.in/downloadapi-manual) separate search from product access. The [INSAT product list](https://www.mosdac.gov.in/docs/INSAT-3DS_Operational_Products_V1.pdf#page=8) supplies the land temperature identifier. [WorldCover](https://esa-worldcover.org/en/data-access) is a map dataset. [DEA Fractional Cover](https://knowledge.dea.ga.gov.au/data/product/dea-fractional-cover-percentiles-landsat/) supplies the example near Canberra.

The original snapshot contained 4,656 API and feed listings and 210,042 dataset records. See the [expansion report](Catalog-coverage.md) for current source counts and exclusions. Labels combine source tags, automated inference and editorial corrections. The [original catalog](Catalog.csv) preserves label evidence for the initial records. The [build report](report.json) records counts and checksums. The 184 original vector scenes cover 46 topics. They are illustrations, never measurements or provider endorsements.

## Maintaining this release

Read [DESIGN.md](DESIGN.md) for the interface rules. Edit the files in [source/journey](source/journey/) and [source/app/web](source/app/web/). The generated assets in the top directory are replaced during a build.

- Update `overrides.json` by stable listing ID for a title, topic, description or scene correction. Keep `topics.json` in append-only order. Each dataset uses one byte for the topic and variant. Edit `art/` for the card illustrations.
- `geography.py` indexes coverage by stable position. Review the source descriptions and the test fingerprint when adding a country label. `labels.py` groups adjacent dataset access and delivery labels. `facets.js` intersects the columns with the Rust results and `browse.js` handles navigation. Only visible cards need their full records loaded.
- `satellite.py` defines the curated records. `satellite-links.json` stores the PDF links in order. `merge.py` patches existing IDs and extends the Rust search indexes without renumbering earlier links. Once published, changing a key creates a new record. Removing content requires a separate migration. The source snapshot lives inside the standalone HTML.
- `approved-routes.json` pins the original 139 examples for 65 listings. Add new public reads in `directory_routes.py`, `registry_routes.py` or `community_routes.py`. Verify each listing, source, destination, parameters and response type. Use `tester.py` for shared rules. Keep `request_rules.py` and `editor.js` in sync. Never add credentials, private data or write operations. Rebuild and restart the server after changing a request.
- `requests.json` is the compiled list used by the local tester. `routes.json` is a URL-only export. A keyless label alone cannot enable the local relay. `direct.js` implements the separate browser-only form. Use the register to prioritize missing endpoints.
- Review supplemental public requests in `expansion/trials.py`, `expansion/keyless_v3.json` and `expansion/doc_picks.json`. `post_reads.py` pins the complete approved POST bodies and endpoints. `post_trial.js` handles browser POST forms. To append reviewed API batches without reharvesting datasets, use `python3 -B build.py --refresh-apis --offline` from `source/journey`. Then run `python3 -B -m expansion.export` and `python3 -B -m expansion.keyless_report` and restart the local server. The optional `python3 -B -m expansion.smoke_trials` performs 17 live provider checks.
- `samples/` contains the JSON responses captured from the supplied links. The file number matches the annotation number. Use the [review sheet](Satellite.csv) to check updates and keep any newly added or revised URLs covered by tests.
- `DESIGN.md` in the source folder is the editable copy. `build.py` publishes it to this folder. Review changes to pinned totals and stable IDs independently of generated output.

Run these checks from this folder with Python 3.9+, Node.js 18+ and Ruby. Allow room for the replacement HTML file plus a 105 MiB free-space reserve. On APFS the build can share unchanged index bytes with the previous copy. The release tests do not contact providers.

```sh
cd source/journey
python3 -B build.py --offline
python3 -B -m expansion.verify
python3 -B -m unittest discover
node test_readings.cjs
ruby test_design.rb < ../../DESIGN.md
```
