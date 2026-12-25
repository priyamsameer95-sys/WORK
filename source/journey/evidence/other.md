# Government and institutional API evidence

## Coverage on 22 December 2026

The base snapshot covers 1,337 stable API IDs outside the Korean, community and world batches. It has 2,119 selected operations for 964 IDs, five entries with field explorers and 368 with guide topics. This is the batch before the parent build joins editorial reviews and historical evidence. The public build uses only the structured extracts in `other.json`. Nothing in the extracts authorizes a request or establishes provider uptime.

| Basis | IDs | What the evidence supports |
| --- | ---: | --- |
| Provider OpenAPI | 136 | Operation paths, field names and titles when available. For large services the preview selects up to eight operations, preferring matching paths and GET. |
| Provider guides | 167 | 137 expose section names only. The other 30 have details from PDFs, examples or forms. A heading about responses does not establish the response schema. |
| Public registry | 417 | 226 UK and 191 French records with publisher, scope and use information. Registry evidence alone cannot establish a working endpoint. |
| Shared protocol | 141 | Includes 113 Australian banking institutions. A standard defines the expected fields, while a provider may implement a different version. |
| Prior snapshot | 381 | Includes 244 archived API Setu issuer specs. The remainder use prior documentation extracts, recorded fields or saved metadata. Availability may have changed. |
| Catalog only | 48 | No trustworthy additional extraction. |
| Blocked | 24 | Documentation restrictions prevented inspection. |
| Unavailable | 23 | The document or the access policy could not be retrieved. |

The last 95 IDs still need provider evidence. Do not advertise these as verified. Missing dates stay unknown. Where known, the date describes the record or retrieval, never a live test. The classifier uses the strongest available evidence for the entry as a whole. The route or input label may come from the catalog even when guide headings were available. The catalog summary, task suggestions and user-facing concepts are explanatory text.

## Acquisition and source matching

The cache generation checked 1,094 distinct HTTPS references across 582 hosts. It saved 635 successful responses. The other references include 120 skipped because the URL also served as an example endpoint. Host rules, inaccessible pages, timeouts and other failures were recorded separately. The [UK register](https://raw.githubusercontent.com/co-cddo/api-catalogue/main/data/catalogue.csv) added one success outside this count. The sandboxed collection used public documentation only, with robots checks, per-host pacing, validated HTTPS destinations and bounded downloads. The source cache stays outside the site.

- UK records match the catalog by normalized name or exact documentation URL, with the API URL used to disambiguate. The [French public service catalog](https://www.data.gouv.fr/dataservices/) matches by official service URL. All 235 French entries matched. Forty-three have a more specific OpenAPI basis and one has a saved operations extract.
- The 244 [archived API Setu specifications](https://github.com/DigitalIndiaArchiver/apisetuarchive/tree/e047d1923a20c9c161817acb6e7edbc826159436) come from a third-party archive. The importer checks the ZIP digest and each issuer's server path before reading the 809 documented operations. Each card uses the issuer's document title and applicable parameter names. File types are labelled explicitly. No credential, personal identifier value, certificate content or consent payload is included.
- Each Australian institution retains its own product URL. The [CDR banking standard](https://consumerdatastandardsaustralia.github.io/standards/#cdr-banking-api_get-products) supplies shared public product inputs and outputs. The examples describe products, never customer accounts.
- `other_tasks.json` keys the authored UK and French use descriptions and additional two-step guides by stable ID. Task suggestions are editorial interpretation. Where possible a document or register URL accompanies each entry so that a reader can check the source.

## Validation and offline replay

From the repository root, check the snapshot against the released inventory and the same validation function used for packing.

```sh
python3 -B source/journey/evidence/other_check.py
```

This checks key identity, duplicate keys, evidence URLs, dates, sensitive strings, operation counts after packing, guide alternatives and issuer output semantics. A separate replay produces a candidate file outside the application tree. From the workspace containing the sibling `work` and `outputs` directories, run

```sh
PYTHONPATH=work/mvp/fetch:work/mvp/extract/packages python3 -B outputs/Common-Indices/source/journey/evidence/other.py work/ci-other
cmp work/ci-other/other.rebuilt.json outputs/Common-Indices/source/journey/evidence/other.json
```

Replay requires the original private cache, Ruby safe YAML loading, the existing collector's URL validator, PyYAML, the `work/fr.csv` export, the earlier `work/mvp/extract` JSON archives and the site's prepared `requests.json`. The cache stores gzipped documents by SHA-256 of the fragment-free URL, sibling retrieval metadata and text extracted from the first 45 pages of each of 23 provider PDFs. Replay makes no network requests. The raw sources and extraction environment are deliberately excluded from deployed files. Review changes to operations, evidence scope and permissions before replacing the checked snapshot.
