# Independent intake review

This review covers a staging snapshot on 21 December 2026 (India time), before final suppression and deduplication. Counts here describe the inputs. Consult the release report for final searchable counts.

## APIs

Loaded 4,656 original rows from the embedded catalog and 6,667 candidates from 13 compressed JSON Lines files. The legacy APIs.guru snapshot was excluded from this check. Of the new candidates, 6,592 come from Korea and 75 from other lanes.

- Within the candidate files, no duplicate normalized IDs, titles, documentation URLs, nonempty request URLs or nonempty specification URLs appeared. None of the 6,667 IDs collided with original IDs. The check lowercased Unicode NFKC text and removed spaces, punctuation and underscores.
- Every candidate had a title, publisher, description, documentation, provenance, input and output notes. Each nonempty address field used HTTPS. These are structural checks. No network calls were made during the review.
- 6,593 candidates lacked a confirmed method, including all Korean records. The Korean fields are labels aggregated across operations. Use the service manual for exact field names and operation URLs. 103 candidates had no explicit authentication classification.
- Exact host comparison between old and new records surfaced Zenodo, World Bank and the European portal. The poverty API and the World Bank Indicators API are separate products. The EU portal also links to an independently hosted WFS. Sharing a site or a publisher is insufficient evidence of duplication.

## Suggested alias map

Retain old IDs for links. Prefer one result when a service has multiple descriptions or versions. This table records suggested review decisions, not a complete list of every possible alias.

| Preferred record | Overlapping records | Product |
|---|---|---|
| science-zenodo | hub-df23d9884b100c8a | Zenodo service and generic portal |
| community-1 | api-0408 | World Bank Indicators v2 |
| api-0090 | fr-35e9fba07f8594b9 | French administrative geography |
| api-0094 | uk-d0602d32c8a05a19, community-2199 | UK Police |
| api-0095 | uk-99fe34692dd3df4d | Flood monitoring |
| api-0167 | fr-2bfee4c32c18e411 | INSEE BDM |
| api-0170 | fr-10fbbd9c552b1846 | Recherche d’Entreprises |
| api-0171 | fr-b6b2b7ae3c0cd72b | French Tabular API |
| api-0172 | fr-57b89df3f4125392 | French catalog API |
| api-0227 | community-2721 | IPMA |
| api-0244 | community-1445 | BOE |
| api-0268 | uk-c1d13fc78bc8938c | UK ONS |
| api-0274 | community-2709 | AEMET |
| api-0289 | fr-fc3904b7b20f05fb | Sirene |
| api-0306 | fr-d5fac284c70cf389 | Géorisques |
| api-0307 | fr-5ab4d414a57dcfab | Melodi |
| api-0324 | uk-18e2a2cc99abdf1d, community-5 | TfL Unified |
| api-0409 | community-2729 | NASA POWER |
| uk-8a3941b93762b942 | community-2764 | GOV.UK Pay |
| uk-5e719a10e1d722d9 | uk-43054afca9450cc8 | GOV.UK Notify |
| fr-6c2b693c42a478aa | fr-d571c264ac9b2e44 | Twisto |
| fr-ac75c688707fcdb8 | fr-b4183b2b138db6a3 | Centre-Val de Loire v2 and v2.1 |
| community-944 | community-1239 | JokeAPI |
| community-81 | community-2200 | URLhaus |

Separate 216 EU portal catalog listings, 47 generic Open Government directory links and 630 French dataset-specific routes under `/api/v1/datasets/` from service counts. For example, two Base Carbone listings vary only by the trailing slash. A registry entry for a specific dataset does not establish an independent service.

## Dataset staging checks

- The 261,444 DOI candidates included 41,010 Dryad file identifiers with an extra slash after the DOI suffix. Of these, 24,514 had a corresponding parent in that same intake. Exclude the child identifiers. Keep the parent when available. Use repository-specific rules because slashes also occur in valid Harvard Dataverse and Environmental Data Initiative DOIs.
- In a checkpoint containing 230,461 Hugging Face repositories, case-insensitive unique IDs coexisted with 120 repeated publisher and normalized title pairs and 18,503 repeated titles. Shared titles may represent forks or independent datasets. 71,155 licenses were unspecified and 32,320 had no format label. A public repository does not establish reuse rights.
- The same checkpoint contained 196 repository names matching sensitive terms despite upstream tag checks. Apply a separate review filter for inappropriate or suspect content. Filter test names and standalone file names as well.
- The European Zenodo intake included 1,051 repeated publisher and normalized title pairs. The Spanish IDEE intake omitted publisher names for 8,616 records. Display a clearly labeled source catalog in this case. Missing modification dates are common. A retrieval date is not a dataset publication date.

Identifier and title checks can catch aliases and copies. Content-level equivalence across mirrors still needs review because this catalog indexes metadata without copying dataset payloads.
