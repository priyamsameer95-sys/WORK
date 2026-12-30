# Add reviewed APIs to Common Indices

Run from the repository root with Python 3. Copy the empty template to a working file outside the repository and fill it with one API operation per row.

```sh
cp intake/api-template.csv ../batch.csv
python add_apis.py ../batch.csv
```

The first run checks the whole batch offline and prints the proposed IDs. Correct any errors and review the provider evidence before applying. Record 1 is the first data row after the header.

```sh
python add_apis.py ../batch.csv --apply
git diff --stat -- intake/catalog.json.gz intake/listings.csv report.json
```

This changes three local release inputs. It appends to the intake archive, refreshes the listings CSV and updates the API total. Existing IDs and listing positions stay fixed. Use the normal publication build and review process to make the changes available on the homepage, in REST search and through MCP. The importer never calls providers or deploys anything.

## Filling the template

Use UTF-8. Quote CSV cells containing commas. Separate list entries with a vertical bar (`|`). A JSON array of objects with the same keys and native arrays for lists also works. Only `tags` is optional.

| Columns | What to enter |
| --- | --- |
| `title`, `provider`, `country`, `topic`, `summary` | Give the operation a descriptive name, identify the publisher and geography, and say what it returns. Use a topic key or label from `report.json`, such as `weather` or `Weather`. |
| `source`, `docs`, `endpoint` | Public HTTPS provider page, documentation and operation URL. Never include secrets, personal data or private addresses. |
| `method`, `format`, `protocol` | Uppercase HTTP method, response format and API protocol. |
| `access` | Choose `No API key required`, `API key required`, `Account required`, `Open access` or `Keyless index`. |
| `price`, `license`, `caution` | Describe documented costs, reuse conditions and limitations. Hold the row for research if you lack evidence. |
| `uses`, `steps`, `inputs`, `outputs`, `tags` | Lists of at least two distinct use cases, request steps, inputs, returned fields and optional search terms. For an operation with no parameters, describe that explicitly as one input entry. |
| `evidence`, `checked`, `verification` | Give a public HTTPS evidence link, actual review date in YYYY-MM-DD and a short account of what you checked. The documentation link can also serve as evidence. |
| `scope`, `reviewed` | Use `docs` after verifying the documentation or `tested` after verifying an actual response. Set `reviewed` to `yes` only once you have checked all claims and links. |

A documented path such as `/stations/{station_id}` requires `scope=docs`. The website labels the displayed request “Example request”. Documentation-only entries never emit a working example URL in the public feed. For `tested`, supply the concrete public endpoint. Only an eligible keyless GET can become an example URL. The importer checks syntax and consistency. A reviewer must verify accuracy and whether links are public.

## Duplicate checks and recovery

The operation ID is derived from the method, host, nondefault port and path. Query strings and trailing slashes do not distinguish operations. Different paths and methods can share a provider. A legacy record without a method reserves its route for all methods. Duplicates in the core export, existing intake or current batch block the entire import.

The script validates staged data against the publisher's counts before replacing files. An ordinary write error rolls back completed replacements. If an interrupted apply leaves `intake/.add-apis-backup`, check that no importer is running. Compare the backups with the release inputs, restore any replaced files from the backups and remove the backup directory only after verifying consistency. The backup of `report.json` belongs at the repository root.
