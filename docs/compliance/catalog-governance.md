# Catalog rights and governance

Proposed operating policy for maintainer review. The December 2026 advisory reviewed baseline `9968f812`. See [source notices](source-notices.md) for proposed public copy and action-specific release conditions. The checks below record the evidence reviewed and the decisions still needed.

## What the directory publishes

Common Indices publishes catalog records, editorial guides and selected runnable requests. The baseline also distributes metadata through HTML pages, JSON and compressed feeds, downloadable catalog files, and an offline edition. An approval must cover every surface carrying the field or asset and the way it is collected.

| Material | Record and review |
| --- | --- |
| Common Indices editorial material | Classifications, original summaries, scenarios and examples have their own authorship and review. Keep source facts traceable and mark transformed provider material as adapted when required. |
| Provider or registry metadata | Preserve the original publisher, source record, import source and field origin. Review the authority to harvest and republish provider descriptions, field lists and database extracts. Check terms for the source collection and exceptions at record level. |
| Provider documentation and assets | Treat linked specifications, copied specifications, logo files, embedded images, saved responses and full payloads as distinct uses. Review the rights for each copied or embedded item and its intended distribution. |
| Provider services and underlying data | Record whether use requires credentials, payment or a contract. Review service access, endpoint behavior and how its output may be displayed, cached or exported. |

Start with [Catalog.csv](../../Catalog.csv), [Catalog-coverage.md](../../Catalog-coverage.md), [the intake report](../../source/journey/expansion/review.md), [the dataset importer](../../discovery_datasets.py), and [the bulk feed generator](../../discovery_feeds.py). The catalog already has provenance, access and some license fields. Keep those facts and track decisions against stable `kind` and `id`. Positions can change between releases.

## Approve by use

Track a decision for each use in the evidence register. Allowed states are `pending`, `approved`, `held`, and `withdrawn`. Every approval has a scope and an owner. Use distinct decisions for new publication, continued publication after a change, and executing requests.

| Use | Approval criteria |
| --- | --- |
| Reference a source | Verify the official landing page or a reliable registry reference, link destination and applicable restrictions. Limit a link-only listing to an identifier, title, publisher, source URL and independently written description as needed. Review applicable access, privacy and copying restrictions for the specific source. |
| Publish a batch or copied metadata fields | Document the basis covering the exact harvested source revision, fields and distribution channels. Identify exceptions and excluded records before building outputs. Check provenance and attribution on the website and in exports that can circulate independently. |
| Publish specifications, samples or provider assets | Obtain a source-specific grant or documented legal basis for the copy, display and distribution. Record version, scope, applicable credit, modifications and limits. Review output for personal information and third-party rights. Prefer a link or a clearly labeled, independently authored synthetic example when permissions are uncertain. |
| Offer a live request | Verify the exact destination, method, bounded inputs, response scope, rate limits, permitted operator and end-user use, and supported browser or relay path. Confirm read-only behavior with the provider documentation. A reviewed POST may be read-only. Check any terms governing response display and export. Require an explicit user action and keep credentials, sensitive inputs, unapproved destinations and write operations outside the preset. A successful test, a keyless endpoint or permissive CORS is evidence about access or behavior. |
| Withdraw or restrict a use | Remove or disable the affected version, field, sample, export or execution path. Update dependent surfaces. Restore only after a fresh review of the reason for withdrawal. |

When permissions are ambiguous, hold the affected reuse or live execution. Retain a narrow provider link only if that listing passes its own review. Use a rights status such as “Provider terms apply” or “Reuse rights unverified” where relevant. An open-source client, service code license, metadata license, and dataset license each have their own scope. Keep access and pricing labels distinct from license and reuse labels.

## Evidence register

Keep approvals, public source URLs and public attribution text in version control alongside this policy. Keep complaint correspondence, private permissions, credentials and sensitive evidence in access-controlled storage. Reference them by case or evidence ID.

| Field group | Minimum record |
| --- | --- |
| Identity | Stable `kind` + `id` or batch ID with membership rule and source revision. Include publisher, original identifier, canonical source, import source and snapshot. |
| Scope | Material or endpoint, exact fields or assets, use and surfaces, and limits on batch size or affected records. Record original, copied, adapted or inferred origin for material fields. |
| Rights | Official terms and license URLs, versions or review dates, permission holder, evidence location and permission basis for each use. Match host/portal terms and any endpoint or dataset overrides. |
| Conditions | Credit text and where it appears, changes made, resource or image exclusions, restriction on purpose or territory, and applicable endpoint quotas and cache/export limits. |
| Technical evidence for live use | Approved path and method, endpoint owner, destination flow, bounded request parameters, output checks and test date. Record separate decisions for browser direct execution and any relay, including the local relay if distributed. |
| Decision | Status by use, reviewer, rationale, approval date, next check, reason for changes and release commit. Queue every unresolved exception for an owner. |

Apply inherited batch clearance only to covered fields and source revisions. Give a record-level exception precedence. If a license or credit varies by record, carry the needed credit through the feed or a stable license reference included with each shard. For CC BY 4.0 material, preserve applicable credit and notices, link the license, and mark modifications. Check whether an upstream party has authority for the specific material. [CC BY 4.0 legal code](https://creativecommons.org/licenses/by/4.0/legalcode.en).

## Existing catalog triage

The baseline coverage report lists 11,840 API listings and 1,011,650 dataset records. Review by source and release surface so that a source-wide decision can cover a defined set without treating each record as cleared.

1. Inventory published fields and files from generators, registries, request definitions and stored samples. Prioritize live presets, copied samples/specifications/images, and large feed contributors. Then review batch metadata and link-only records.
2. Record source-level permission and sample each field mapping, including variant schemas and exceptions. Scan the full set for missing provenance or licenses, stale terms, suspicious links, and possible sensitive metadata. Send flagged rows and exceptional licenses to human review. Sampling tests the pipeline. Approval depends on the documented scope.
3. Check that indexed pages, feed shards, downloadable files and offline assets represent the same rights decisions. Inspect whether source credits survive when a file is shared on its own. Record the reviewed, held and unknown counts per source and surface.
4. Propose checks before each release that adds a provider, import revision or new use. Set initial re-review targets of 90 days for runnable presets and 180 days for high-volume metadata sources. Reopen approvals on provider changes, suspected sensitive content, redirect or ownership changes, or a rights report. A changed permission or expired review puts the affected expanded use on hold pending review. Set final intervals when an operator assigns owners.

### Sample review rows

These are scoped evidence checks against actual catalog references. Keep them pending until the stated verification is recorded.

| Record or batch | Evidence and next decision |
| --- | --- |
| Open-Meteo, `community-0` | The source terms distinguish the free service's noncommercial use and call limits from the CC BY 4.0 license on weather data. Verify how the deployment and its users fit the service terms. Check that samples and derived output carry required credit. [Open-Meteo terms](https://open-meteo.com/en/terms). |
| Art Institute of Chicago, `community-87` | The API documentation shows resource-specific license notices and distinguishes collection metadata from artwork images. Check the precise endpoint’s license notices and the resource’s image rights. Hold copied images where status is missing or mixed and preserve the relevant notices for approved samples. [API documentation](https://api.artic.edu/docs/). |
| AGMARKNET daily mandi prices, `api-0034` | The baseline lists it as key-required and metadata-only. The OGD portal refers to the license field on individual dataset records and GODL excludes some categories, including personal information. Verify the resource-specific license and attribution before expanded reuse. The resource page returned no dataset-specific license in the review view. [OGD portal terms](https://data.gov.in/terms-of-use), [GODL](https://data.gov.in/Godl), [provider resource](https://data.gov.in/resource/current-daily-price-various-commodities-various-markets-mandi). |
| Dateno portal metadata and Google Dataset Search metadata | The manifest credits both sources. Dateno identifies its data and documentation as CC BY 4.0. Google AI’s Kaggle Version 1 page identifies `dataset_metadata_2020_08_17.csv` and CC BY 4.0. Match the imported fields and snapshot to that licensed metadata file. Preserve attribution and modification notices with the applicable API and dataset feed parts. Confirm the originating rights before reusing underlying datasets. [Dateno registry](https://github.com/datenoio/dataportals-registry#license-and-community), [Google Dataset Search help](https://datasetsearch.research.google.com/help), [Google metadata distribution, Version 1](https://www.kaggle.com/datasets/googleai/dataset-search-metadata-for-datasets/versions/1). |

## Rights, privacy and abuse reports

Apply the [private grievance process](private-grievance-process.md) for intake, restricted evidence, deadlines and decisions. The operator assigns a monitored intake channel and backup reviewer before publishing support instructions. Public instructions should ask for the listing URL or stable ID, affected field or file, reason, requested correction and reply address. For a rights claim, ask the reporter to identify the work and explain their relationship to it. Ask reporters to withhold credentials and raw personal information and give them a private method for sensitive evidence.

1. Open a private case with a timestamp, scope, impact, decision owner and any applicable response deadline. Acknowledge receipt. Route formal legal notices to the designated reviewer promptly to determine any jurisdiction-specific procedure.
2. For an exposed secret, suspected personal-data exposure, harmful redirect, or an endpoint causing unauthorized changes, disable the affected surface promptly while the owner investigates. Restrict the case evidence and follow the operator’s incident procedure as needed. For other notices, review source terms and verify enough information to decide the requested action.
3. Choose the narrowest effective correction. Disable the request, remove a sample, correct the attribution, remove the listing, or suspend the affected import. Rebuild all surfaces carrying the content, including indexes, standalone metadata, catalog shards, saved examples and offline files. Check controlled caches, older deployment URLs and immutable record assets. Confirm excluded material is absent from generated assets and remains excluded on re-import. Record any remaining third-party copies or search removal requests and prevent the next import from recreating the removed content.
4. Tell the reporter the decision and how to request reconsideration. Limit notices to details the operator can share. Record reasoning, verification, date and any restoration condition. A second reviewer checks contested restorations and the release owner signs off on regeneration.

Confirm the intake contact, assigned owners, evidence storage and suppression process before adopting this policy.
