# Common Indices · v2 Alpha catalog coverage

**11,840 API listings and 1,011,650 dataset records** are discoverable in this local edition, assembled on 21 December 2026 in India. Search runs locally. Opening an external reference or a provider request can contact another site.

[Search](https://commonindices.com/) · [API export](Searchable-APIs.csv.gz) · [Build report](report.json) · [Source audit](source/journey/expansion/review.md) · [Intake log](source/journey/expansion/intake.json)

## What the numbers mean

| Record type | Original snapshot | Hidden from search | Additions | Searchable |
| --- | ---: | ---: | ---: | ---: |
| APIs, feeds and documented protocols | 4,656 | 929 | 8,113 | 11,840 |
| Dataset records | 210,042 | 676 | 802,284 | 1,011,650 |

The counts refer to metadata records. The platform hosts guides and references. Providers host the underlying services and data. The catalog includes community references and services with credentials or use restrictions. A listing does not establish free access, reuse permission or current availability.

## Distribution and testing

The prior edition indexed 10,394 API listings. A single bulk registry supplied 6,592 South Korean services, or 63.4% of those listings. This reflected source availability. It does not measure demand, traffic or national API production. The current country filter matches 6,605 South Korean listings (55.8%) including other sources. [Country coverage](Country-coverage.csv) counts a listing in each applicable region. Rows may overlap.

- [India](https://commonindices.com/#tab=apis&country=India) grew from 131 to 425 listings. This includes 21 new Indian public services, 29 Indian data institutions and 244 dated issuer contracts from the [2021 API Setu archive](https://github.com/DigitalIndiaArchiver/apisetuarchive). Each issuer contract is a historical reference. Availability today is unverified. A partner client ID, an API key and user consent are required. [110 India listings have prepared requests](https://commonindices.com/#tab=apis&country=India&try=1). Of these, 107 have editable inputs or selectable presets.
- The new international collection adds 1,181 independently hosted catalog APIs in 148 countries and regions, including the 29 Indian institutions. It includes 544 OAI-PMH repositories, 283 CKAN sites, 186 GeoNode services, 72 OpenDataSoft portals, 54 Dataverse installations and 42 NADA catalogs. The examples returned HTTP 200 and matched their protocol at import. OAI-PMH previews identify the repository or list supported metadata formats. An institution’s location and a dataset’s subject geography can differ.
- Portal names, publisher locations and addresses are adapted from the [Dateno Data Portals Registry](https://github.com/datenoio/dataportals-registry) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Common Indices selected one service per host, normalized the names, added protocol guides and tested public examples. Underlying data has its own access rules.
- The catalog adds 1,446 listings in total. The [India harvest](source/journey/expansion/india_v3.py), [state sources](source/journey/expansion/india_extra_v3.py) and [international harvest](source/journey/expansion/global_v3.py) retain reproducible source information. Historic links retain their positions. API harvesting is separate from the unchanged dataset pack.

The [Try now filter](https://commonindices.com/#tab=apis&try=1) covers 2,107 searchable listings, up from 692. Of those, 1,990 have editable inputs or selectable presets and 117 have fixed examples. 989 other listings have a browser query editor. They require a valid public endpoint and a provider that permits browser reads. [The full register](Tester-coverage.csv) lists the access label from ingestion, supporting evidence or reason for a gap, and visibility. Archived entries are excluded from the numbers above.

[No API key](Keyless-coverage.csv) matches 2,935 active listings after correcting conflicting access labels. The 1,954 prepared requests include 1,847 with editable controls and 107 with fixed examples. The remaining 966 browser editors and 15 provider-specific services do not offer a confirmed one-click request. These include services with incomplete URLs, blocked origins, special client or contact requirements, tax identifiers and email delivery. A successful sample is a point-in-time check.

## API documentation

The new API set includes provider, name, country or region, topics, summary, source, documentation and input and output notes. The compressed [CSV](Searchable-APIs.csv.gz) includes all active APIs with local detail links, available endpoints, method, access and review information. Blank cells indicate absent source information. The [original catalog](Catalog.csv) preserves historical positions and label evidence.

| Evidence for the 8,113 additions | Count |
| --- | ---: |
| Documentation link and input and output notes | 8,113 |
| Stated authentication or key requirement, including explicit keyless access | 8,010 |
| HTTP method captured | 1,520 |
| Direct address or request example captured | 1,269 |

[South Korea’s public data register](https://www.data.go.kr/data/15121937/fileData.do) supplies 6,592 of these additions from 295 providers. Its July 2026 register lists Korean field labels across operations. They may differ from wire parameter names. Each record links to the service manual for exact request construction. Eight sampled Korean record pages matched their titles. Availability of the entire register has not been checked individually. English topic terms make searches such as [South Korea groundwater](https://commonindices.com/#q=South+Korea+groundwater) possible. The original names and fields remain in Korean.

The 75 other additions from the previous import span public institutions, civic services, research, learning, transport and international organizations. [ONDC logistics](https://commonindices.com/#q=ONDC+logistics) describes a participant protocol whose host depends on onboarding. The archived APIs.guru candidates were withheld because the older snapshot did not establish current access and service identity to the same standard. The European service harvest stopped when the portal returned HTTP 403. Only one individually confirmed European WFS entry from that assignment is included.

## Dataset sources

| Source | Added | What a user can inspect |
| --- | ---: | --- |
| [Hugging Face](https://huggingface.co/datasets) | 472,861 | Public repository ID and card, account, modification date, format or modality, optional task, language, size, license and reported downloads |
| [Google Dataset Search metadata for datasets](https://www.kaggle.com/datasets/googleai/dataset-search-metadata-for-datasets) | 220,395 | Persistent DOI, title, repository and available date from the 17 August 2020 metadata snapshot |
| [France’s open data register](https://www.data.gouv.fr/datasets/catalogue-des-donnees-de-data-gouv-fr) | 81,138 | Dataset page, organization, available file types, reported license, update frequency and date |
| [European data portal](https://data.europa.eu/data/sparql?locale=en) | 25,755 | Dataset page, contributing catalog, supplied organization when available and modification date |
| [South Korean public data register](https://www.data.go.kr/data/15121937/fileData.do) | 2,135 | File record, provider, data format, update frequency and topic keywords |

The research records use adapted metadata by Google AI under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Filtering, selection, field normalization and topic labels are Common Indices changes. Metadata attribution does not grant reuse rights for underlying datasets. For current rights, access and versions, use the source links.

Repository entries include machine learning datasets. They account for about 47% of the final collection. Country labels describe source catalog scope, which can differ from the subject of a dataset. A catalog name appears where the European record lacks a publisher. Public repository download counts refer to the import snapshot and do not feed the separate Popular ranking. Try [rainfall repositories](https://commonindices.com/#q=hugging+face+rainfall) or [PANGAEA temperature](https://commonindices.com/#q=PANGAEA+temperature).

## Duplicate checks and limits

- The API pass checks stable IDs, normalized provider and product names, documentation identifiers and specific request URLs. Shared manuals and base gateways can cover independent contracts. An [alias map](source/journey/expansion/aliases.json) resolves known overlaps. The archive preserves original positions and old links.
- Original datasets use catalog identity plus normalized publisher and title for duplicate review. New records face both source identifier and normalized title checks across the collection. The importer folds Unicode, punctuation and common version suffixes. It retains one representative per matched title. Distinct datasets sharing a title can be excluded. Different titles for the same content can survive. Content equality would require separate evidence from the providers.
- Of 998,026 staged dataset candidates, 195,742 were excluded. This includes 93,976 duplicate or ambiguous titles, 41,010 Dryad file DOIs, 58,219 thin records or subsets, 1,387 unsuitable names or filenames, and 1,150 low-information records. Additional filtering took place before staging. The research archive selection excludes general journal article records and retains selected research repositories. The process does not certify every record as current or independently reusable.
- All 196 compressed dataset pages passed SHA-256 verification. Release checks reconciled source counts, original and new positions, required fields and card rendering. The dataset export produced 1,011,650 rows with a nonempty reference on every row. Link structure checks do not test remote uptime.

## Rebuild and inspect

Keep `datasets.js` next to `Common-Indices-MVP.html`. The browser loads this 36.5 MiB companion file for dataset search and detail pages. The API index extends the existing Rust/WebAssembly engine. A separate worker indexes additional dataset metadata on demand. The first dataset search can take a few seconds.

From `source/journey`, the following commands use the packaged snapshot without calling providers.

```sh
python3 -B -m expansion.verify
python3 -B -m expansion.export
python3 -B -m expansion.keyless_report
python3 -B -m unittest discover
```

To stream the full dataset catalog as CSV, run `python3 -B -m expansion.export --datasets` and direct the output to a destination with enough space. The stored release uses compressed pages in place of a second full CSV. `expansion.json` stores the supplemental API records, grouping, topic labels, page hashes and suppressed IDs. `report.json` records searchable totals. The legacy label and popularity breakdowns describe the original snapshot. The tester object records both the full register and active coverage. The `expansion` section and `availableTesterListings` describe the searchable edition.

Source collectors and editorial records are in [expansion](source/journey/expansion/). The [intake log](source/journey/expansion/intake.json) identifies temporary staging batches by hash, count and source date. The release keeps the accepted records and omits temporary batches. Regular builds read the packaged files. For a fresh harvest use a separate staging copy with sufficient disk space, review the sources and input manifests, and use `build.py --refresh --offline` only after rebuilding the staging directory. Fresh provider data can reorder appended positions. Compare IDs with the previous edition before publishing new links. A partial or rate-limited harvest must be reviewed separately. No remote release is performed by the build.

