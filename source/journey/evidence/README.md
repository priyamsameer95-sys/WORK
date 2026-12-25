# API preview sources

The build matches public evidence to the stable IDs in `Searchable-APIs.csv.gz`. The research data is independent of request eligibility. Only the existing tester and its approved presets can send requests. The preview uses inert strings and local controls. Showing a recorded response or a protocol plan does not establish present availability.

## Offline rebuild

From `source/journey` run these commands in order. The publication script below writes a local directory only.

```sh
python3 -B build.py --offline
(cd ../.. && python3 -B publish.py)
python3 -B evidence_report.py
python3 -B -m unittest discover
python3 -B evidence/community_check.py
python3 -B evidence/other_check.py
node test_library.cjs
ruby test_design.rb < DESIGN.md
(cd ../.. && python3 -B -m unittest discover)
```

The report and local review HTML go beside the project, in `Common-Indices-Details-Review`. The CSV contains a separate row per active ID and links to port 8777. The JSONL file also includes the extracted fields. Keep this review folder separate from the site. Review has no effect on the live request allowlist.

Start `python3 -B evidence_test.py` and visit `http://localhost:8797/audit` in a browser. The local fixture mounts all active API components from the generated distribution, visits no providers and checks section integrity, overflow, access facts and local interaction. In the reviewed guides it tests a local choice, chart or navigation. Run once at each target width. Treat the result as component coverage. It cannot measure content accuracy, provider uptime, user comprehension or assistive technology behavior.

## Source batches

- [Community](community.md) documents the fetch policy and the three first passes over the public developer directory. [Government and institutional](other.md) covers the base public registers and API specifications. Their counts refer to source batches before the additional reviews.
- `korea.py` derives service-level dictionary labels from the official Korean public API register. English glosses preserve original Korean labels. `korea_extra.py` adds named functions with separately sourced input and output keys for selected services. A function name alone cannot determine a URL or HTTP method. The service overview can span operations.
- `world.py` checks published repository metadata at the approved addresses using documented standards. Saved records are partial. Replaying without flags retains the existing checkpoint. `--deferred` retries eligible deferred records. Use `--refresh` only for a new, intentionally scheduled collection. Never retrieve underlying data files to populate a preview.
- `archives.py` uses a reviewed mapping of third-party historical OpenAPI snapshots. Label these as historical even when the service is still available. `editorial.json`, `recovered.json`, `community_rescue.json`, `community_final.json` and `other_rescue.json` contain subsequent source-specific reviews. Some combine published fields with explanatory text. Existing pilot guides and profiles retain priority in the UI.
- `pack_evidence.py` rejects ID mismatches, duplicate JSON keys and invalid status values. It filters unsafe references and strings before writing compressed shards of at most 64 entries. The build rebuilds the comparison suggestions within the same topic. Source additions must be followed by a fresh build and parity test. Review any stale links, automated headings, inferred relevance, historical definitions and route versions before release.

## Interpretation

A missing or restricted guide stays marked in the review. The project-fit check uses catalog attributes and only links to related listings. It never borrows their data. A documentation heading is a navigation aid. A field checklist describes a local selection. Neither establishes a response schema. Blank capture dates mean that the capture date was not established. Raw crawled pages, request logs, private fixtures and credentials are excluded from the published assets.
