# Common Indices · v2 Alpha catalog coverage

The release catalog contains **13,121 API listings and 1,012,667 dataset records**. Opening external references and sending requests can contact providers.

[Original API export](Searchable-APIs.csv.gz) · [Build report](report.json) · [Source audit](source/journey/expansion/review.md) · [Earlier intake log](source/journey/expansion/intake.json)

## What the numbers mean

| Record type | Original snapshot | Hidden from search | Additions | Searchable |
| --- | ---: | ---: | ---: | ---: |
| APIs, feeds and protocol references | 4,656 | 938 | 9,403 | 13,121 |
| Dataset records | 210,042 | 103 | 802,728 | 1,012,667 |

The counts refer to metadata records. Common Indices hosts guides and references. Providers host the underlying services and data. A listing alone establishes neither free access nor permission to reuse content. The catalog includes dated contracts, partner-only services and references with unknown current availability.

## Agriculture · 29 December 2026

The [listing index](intake/listings.csv) adds 54 dataset records and 22 API routes. Of these routes, 21 were accessible without a key during review, including three filter helpers. AgroDataCube requires a token. Dashboard routes can change without notice. Each listing describes the checks performed and links to the provider.

Two crop workbooks share one ZIP. Four dashboards offer both a spreadsheet export and a JSON route. The catalogue distinguishes the workbooks by filename and the exports by access method. Field guides contain metadata only.

## Global and community sources · December 2026

[Browse intake listings](https://commonindices.com/#q=new+sources) · [Listing index](intake/listings.csv)

The two CSVs contained 4,568 rows. After removing 2,000 cross-file copies, 40 existing listings and 49 internal repeats, 1,234 API references and 384 datasets qualified for publication. Another 861 entries remain outside the release. The interactive listings contain 1,347 charts with source data and 271 field or product guides. A catalog count measures the contents of a directory. The record's stated check scope determines which resources were verified.

Dateno [Data Portals Registry](https://github.com/datenoio/dataportals-registry) discovery metadata has been adapted under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Individual services have separate terms. Where only an HTTP directory was available, the feed cites the registry and keeps the original URL as a reference with a warning.

## India and Nordic workbooks · 23 December 2026

The 21 December edition had 11,840 API listings and 1,011,650 datasets. This edition adds 34 API listings, consolidates two duplicates, moves a portal to a guide and adds six datasets. The net change is **31 API listings and six dataset records**. The three older IDs are `community-4` (kept `api-0057`), `community-2715` (kept `api-0164`) and `community-1846` (directory guide under IN-002, with `api-0084` retained as a separate partner reference).

The [73 registry rows](source/journey/intake/lineage.json) supplied by the two workbooks map to [93 researched entries](source/journey/intake/records.json). Some rows cover several services. Workbook estimates for the number of datasets or APIs hosted elsewhere do not count as individual imports. Search by a row code such as `NO-005` to see the matching entries in All.

| Workbook group | Registry rows | Entries | New APIs | Existing listings updated | New datasets | Separate guides | Prepared GETs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| India | 36 | 50 | 3 | 17 | 6 | 24 | 4 |
| Denmark | 8 | 9 | 6 | 2 | 0 | 1 | 3 |
| Norway | 7 | 8 | 5 | 3 | 0 | 0 | 2 |
| Sweden | 11 | 13 | 11 | 2 | 0 | 0 | 8 |
| Finland | 10 | 11 | 9 | 2 | 0 | 0 | 5 |
| European Union | 1 | 2 | 0 | 2 | 0 | 0 | 1 |
| **Total** | **73** | **93** | **34** | **28** | **6** | **25** | **23** |

Of the 28 updated listings, 24 are APIs and four are existing ONDC and API Setu references with restricted access. The 25 separate guides cover 15 portals, nine further restricted services and one unresolved historical Co-WIN reference. They are excluded from both headline totals. The prepared GETs column overlaps the API columns.

The records include 48 sourced excerpts across 47 APIs and one dataset. Of 38 requests checked with a browser origin, 35 passed response checks. Finland’s open data catalogue, AISHE and UDISE+ returned HTTP 403. The [23 prepared GETs](source/journey/intake/trials.json) include 16 with controls and seven fixed examples. All 23 default requests passed a [direct in-app browser check](source/journey/intake/browser-checks.json). Neither the saved excerpts nor the checks guarantee future service availability.

## Distribution and testing

[Country coverage](Country-coverage.csv) counts a listing in each applicable region. Rows may overlap. The current India filter finds 426 listings, including 110 prepared requests, 107 with editable or selectable controls and 244 historical API Setu contracts. South Korea accounts for 6,605 listings (55.6%). The distribution reflects source selection and says little about traffic or demand.

| Country filter | API listings | Prepared requests | Editable or selectable |
| --- | ---: | ---: | ---: |
| Denmark | 26 | 18 | 18 |
| Norway | 29 | 16 | 15 |
| Sweden | 31 | 23 | 18 |
| Finland | 33 | 24 | 19 |
| European Union | 60 | 15 | 12 |

### Earlier import · 21 December 2026

Before that import, a single bulk registry supplied 6,592 South Korean services among 10,394 API listings (63.4%).

- India grew from 131 to 425 listings. This included 21 Indian public services, 29 Indian data institutions and 244 dated issuer contracts from the [2021 API Setu archive](https://github.com/DigitalIndiaArchiver/apisetuarchive). Each issuer contract is a historical reference. Availability today is unverified. The archived requirements include partner credentials and user consent.
- The international collection added 1,181 independently hosted catalog APIs in 148 countries and regions, including the 29 Indian institutions. It includes 544 OAI-PMH repositories, 283 CKAN sites, 186 GeoNode services, 72 OpenDataSoft portals, 54 Dataverse installations and 42 NADA catalogs. The examples returned HTTP 200 and matched their protocol at import. OAI-PMH previews identify the repository or list supported metadata formats. An institution’s location and a dataset’s subject geography can differ.
- Portal names, publisher locations and addresses are adapted from the [Dateno Data Portals Registry](https://github.com/datenoio/dataportals-registry) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Common Indices selected one service per host, normalized the names, added protocol guides and tested public examples. Underlying data has its own access rules.
- This import added 1,446 listings in total. The [India harvest](source/journey/expansion/india_v3.py), [state sources](source/journey/expansion/india_extra_v3.py) and [international harvest](source/journey/expansion/global_v3.py) retain reproducible source information. Historic links retain their positions. The dataset pack remained unchanged during that import.

### Current request coverage

| Displayed scope | Searchable | Editable or selectable | Fixed examples | Browser editor only | Provider guidance |
| --- | ---: | ---: | ---: | ---: | ---: |
| All API listings | 11,871 | 1,993 | 123 | 988 | 8,767 |
| [No API key](Keyless-coverage.csv) | 2,966 | 1,850 | 113 | 965 | 38 |

The local register includes prepared requests for 2,116 listings, including 1,963 labeled as requiring no key. The static browser preview excludes 18 request variants across 14 listings because of incompatible URLs or headers. One affected listing retains another variant. This leaves 2,103 listings in the browser tester, including four special POST forms. These counts measure configured controls, and the workbook check covers actual responses for a subset. Editable or selectable counts include four browser POST requests. Some services require custom headers. A browser editor needs a valid public URL and a provider that permits reads from the browser. Provider guidance covers sign-up, partner access, incomplete evidence and other cases without a prepared request.

The [full register](Tester-coverage.csv) preserves the ingestion label, evidence or reason for a gap and visibility. The table uses the access labels displayed on active listings after corrections. [Preview operations](Preview-operations.csv.gz) count individual choices, so one listing can contribute multiple rows. A prepared request describes an available control. Only a recorded check establishes a point-in-time result.

## API documentation

The [Original API export](Searchable-APIs.csv.gz) covers active listings with detail links and available documentation, access, endpoint, method and evidence fields. Blank cells indicate absent source information. The [original catalog](Catalog.csv) preserves historical positions and label evidence.

| Evidence for the 8,147 additions | Count |
| --- | ---: |
| Documentation link | 8,147 |
| Documentation link and input and output notes | 8,130 |
| Access label more specific than “Check provider” or “Check access” | 8,043 |
| HTTP method captured | 1,552 |
| Direct address, template or request example captured | 1,303 |

The [detail evidence breakdown](report.json) covers all 11,871 listings. It classifies 7,011 as registry records, 1,849 as documentation, 1,363 as protocol references, 503 as snapshots, 307 as catalog entries and 282 as specifications. A further 314 are marked blocked and 242 unavailable. Registry fields, protocol descriptions and saved examples can support exploration even where a complete live request is missing.

[South Korea’s public data register](https://www.data.go.kr/data/15121937/fileData.do) supplies 6,592 of these additions from 295 providers. Its July 2026 register lists Korean field labels across operations. They may differ from wire parameter names. Each record links to the service manual for exact request construction. Eight sampled Korean record pages matched their titles. Availability of the entire register has not been checked individually. English topic terms make searches such as [South Korea groundwater](https://commonindices.com/#q=South+Korea+groundwater) possible. The original names and fields remain in Korean.

The 75 other additions in the 10,394-listing edition span public institutions, civic services, research, learning, transport and international organizations. [ONDC logistics](https://commonindices.com/#q=ONDC+logistics) describes a participant protocol whose host depends on onboarding. The archived APIs.guru candidates were withheld because the older snapshot did not establish current access and service identity to the same standard. The European service harvest stopped when the portal returned HTTP 403. Only one individually confirmed European WFS entry from that assignment is included.

## Dataset sources

| Source | Added | What a user can inspect |
| --- | ---: | --- |
| [Hugging Face](https://huggingface.co/datasets) | 472,861 | Public repository ID and card, account, modification date, format or modality, optional task, language, size, license and reported downloads |
| [Google Dataset Search metadata for datasets](https://www.kaggle.com/datasets/googleai/dataset-search-metadata-for-datasets) | 220,395 | Persistent DOI, title, repository and available date from the 17 August 2020 metadata snapshot |
| [France’s open data register](https://www.data.gouv.fr/datasets/catalogue-des-donnees-de-data-gouv-fr) | 81,138 | Dataset page, organization, available file types, reported license, update frequency and date |
| [European data portal](https://data.europa.eu/data/sparql?locale=en) | 25,755 | Dataset page, contributing catalog, supplied organization when available and modification date |
| [South Korean public data register](https://www.data.go.kr/data/15121937/fileData.do) | 2,135 | File record, provider, data format, update frequency and topic keywords |
| [India workbook](source/journey/intake/records.json) | 6 | AMFI net asset values, Delhi GTFS schedules, Lok Dhaba election results, Indian Administrative Service cohorts (1951–2020) and separate Supreme Court and High Court judgment archives |

The 220,395 Google Dataset Search records use adapted metadata by Google AI under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Filtering, selection, field normalization and topic labels are Common Indices changes. Metadata attribution does not grant reuse rights for underlying datasets. For current rights, access and versions, use the source links.

Repository entries include machine learning datasets. They account for about 47% of the final collection. Country labels describe source catalog scope, which can differ from the subject of a dataset. A catalog name appears where the European record lacks a publisher. Public repository download counts refer to the import snapshot and do not feed the separate Popular ranking. Try [rainfall repositories](https://commonindices.com/#q=hugging+face+rainfall) or [PANGAEA temperature](https://commonindices.com/#q=PANGAEA+temperature).

## Duplicate checks and limits

- The API pass checks stable IDs, normalized provider and product names, documentation identifiers and specific request URLs. Shared manuals and base gateways can cover independent contracts. An [alias map](source/journey/expansion/aliases.json) resolves known overlaps. The archive preserves original positions and old links.
- Dataset ingestion uses the same catalog namespace and provider identifier for original and supplemental inputs. It preserves provider version IDs and tracks short or shared titles as review signals. The [legacy alias review](source/journey/expansion/dataset-alias-review.json) restored 573 entries at their original positions. The restored entries include 43 distinct published ACT periods, 153 datasets with separate provider endpoints, 209 current WHO indicator codes, and 168 data.gov.in resources from separate collections. A further 103 legacy aliases remain suppressed, including archived records and possible mirrors. The underlying 196 compressed pages and their checksums are unchanged.
- In the earlier dataset import, 195,742 of 998,026 staged candidates were excluded, leaving 802,284 accepted records before the six new India records. This includes 93,976 duplicate or ambiguous titles, 41,010 Dryad file DOIs, 58,219 thin records or subsets, 1,387 unsuitable names or filenames, and 1,150 low-information records. Additional filtering took place before staging. The research archive selection excludes general journal article records and retains selected research repositories. The process does not certify every record as current or independently reusable.
- Verification covered 196 compressed dataset pages and 1,012,229 unique active dataset identities. These counts describe catalog metadata. Providers control continued availability and reuse of the underlying data.

## Rebuild and inspect

Keep `datasets.js` next to `Common-Indices-MVP.html`. The browser loads this 36.5 MiB companion file for dataset search and detail pages. The API index extends the existing Rust/WebAssembly engine. A separate worker indexes additional dataset metadata on demand. The first dataset search can take a few seconds.

From `source/journey`, the following commands use the packaged snapshot without calling providers.

```sh
python3 -B -m expansion.verify
python3 -B -m expansion.reconcile
python3 -B -m expansion.export
python3 -B -m expansion.keyless_report
python3 -B evidence_report.py
python3 -B public_report.py
python3 -B -m unittest discover
```

To stream the full dataset catalog as CSV, run `python3 -B -m expansion.export --datasets` and direct the output to a destination with enough space. The stored release uses compressed pages in place of a second full CSV. `expansion.json` stores the supplemental API records, grouping, topic labels, page hashes and suppressed IDs. `report.json` records searchable totals. The legacy label and popularity breakdowns describe the original snapshot. The tester object records both the full register and active coverage. The `expansion` section and `availableTesterListings` describe the searchable edition.

Source collectors and editorial records are in [expansion](source/journey/expansion/). The [intake log](source/journey/expansion/intake.json) identifies temporary staging batches by hash, count and source date. The release keeps the accepted records and omits temporary batches. The [workbook import](source/journey/public_sources.py) applies the reviewed entries and prepared requests separately. Regular builds read the packaged files. For a fresh harvest use a separate staging copy with sufficient disk space, review the sources and input manifests, and use `build.py --refresh --offline` only after rebuilding the staging directory. Fresh provider data can reorder appended positions. Compare IDs with the previous edition before publishing new links. A partial or rate-limited harvest must be reviewed separately. No remote release is performed by the build.

Use `python3 -B -m expansion.reconcile --batches /path/to/archived/batches --replay --ledger /path/to/dispositions.jsonl` to re-evaluate the exact historical inputs without publishing or changing the catalog. Replay checks the archived bytes and reports accepted records, title review signals, duplicate identifiers and validation rejections. The release retains the manifests for 114 selected batches and 998,026 dataset candidates. All 114 selected historical batch files are currently unavailable in this checkout, so the 93,976 historical title rejections can be counted from the manifest and build report. An exact record-level recovery requires those archived batches.

