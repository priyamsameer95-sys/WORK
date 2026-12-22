# Common Indices · Product and interaction audit

**Historical audit** · For current design decisions use the [2027 Master Edition](brand/common-indices-master-brand-audit-and-ux-blueprint.pdf) and [design guide](DESIGN.md). The master reserves topic art for the Results header. Earlier observations below describe prior builds.

**Decision** · Give people one search field, a way to browse when the question is open, and a workspace when they are ready to try something. Each stage earns its space by answering a different question. A single search and a single record identity connect them.

**Scope** · v2 Alpha. Source and template review across the catalog, with selected end-to-end checks. This is a review of the product flows, not an independent check of every provider, a usability study or a claim of accessibility conformance.

## The first minute

1. **Find** · A person who needs groundwater measurements sees the name, counts, search field and a working Groundwater example. The counts are shortcuts into the catalog. The examples show the vocabulary that works. No signup or graphic stands between the person and the query.
2. **Choose** · Compare subject, scope, publisher, geography and access. A user can distinguish water levels from water quality without opening either. The title leads. A link such as Try API promises a prepared example, while View details makes a smaller promise. The source of a dataset may differ from the places it describes.
3. **Understand** · Show the task and conditions, then evidence. A saved example has a date, source and label. A record of available files can be useful even if the files themselves need permission.
4. **Use** · Pick a task, change an input, run explicitly, inspect the response and copy JSON or code. The current inputs determine the request. Provider terms apply. The user can go back to the same results.

## How the review was done

I used [Genjutsu](https://github.com/AThevon/genjutsu) as a review method. [Paint](https://github.com/AThevon/genjutsu/tree/main/skills/paint) informed the visual hierarchy. [Bunshin](https://github.com/AThevon/genjutsu/tree/main/skills/bunshin) informed three independent source reviews covering discovery, details and auxiliary flows. [Cast](https://github.com/AThevon/genjutsu/tree/main/skills/cast) informed motion and reduced-motion checks. The repository supplies design guidance and checks. The product keeps its own brand, markup and Rust index.

The repository's read-only [static audit](https://github.com/AThevon/genjutsu/blob/main/skills/_jutsu/design-audit/scripts/audit.py) was run separately on source/journey and source/app. Before the redesign it examined 25 and 6 files respectively. Four of 28 checks in each pass did not apply, including framework-only checks. It flagged 33 hover selectors, two outline resets, five JavaScript timing patterns and one missing motion guard across the two scans. Those counts describe code patterns. The guard is in the bundled journey CSS. Copy feedback timers and a focus outline moved to a parent need different treatment from continuous animation or invisible focus. Runtime verification is needed because much of the HTML comes from JavaScript.

## Page and flow decisions

| Surface | Friction found | Reading and action order | Why it matters |
| --- | --- | --- | --- |
| Home | Large mark competed with the field. Counts looked like static text. | Compact signature, linked counts, one query, working examples and Explore. | People can start with a topic or browse without knowing an API name. |
| Suggestions | Direct choices favored APIs. Deleting a draft reset the whole view. | Typed words, corrections, relevant suggestions, Enter for full search. Keep filters and allow Escape to restore the query. | Editing is reversible. Reviewed datasets can also be suggested. Full search covers more than autocomplete. |
| All | A late dataset response shrank eight APIs to three. A title competed with scenery. | Query and active view, filters, count, first three of each matching type, links to each full list. | A stable first group keeps the target still while datasets load. |
| APIs | A testable endpoint and a keyless reference looked equivalent. | Name, task, publisher and coverage, key requirement, format and a single action. | Authentication, test readiness and actual availability are separate facts. |
| Datasets | Source date and catalog name could look like a data sample. | Title, publisher and catalog, access and format, then the record link. | Users can check the field, place and date they need before integrating. |
| Countries | One filter duplicated the place finder. Counts were spoken as two unlabeled numbers. | Place finder, country, API coverage and dataset catalog counts, then the combined result. | The country choice applies to both types. Restore the place when returning. |
| Explore | Repository stars hid most sources. Every card repeated the ranking explanation. | Weekly examples where available, mixed APIs and datasets. Reviewed guides is an explicit subset. | Interest in a repository cannot measure use of an unrelated government service. |
| Filtering | Hidden constraints made some empty results hard to explain. | Keep selected filters removable. Put secondary choices behind More filters. Show the scope and offer reset or all matches. | Recovery should preserve the original question. |
| Pagination and history | Button-only cards lacked standard link behavior. One broken record could block an entire batch. | Stable links, browser Back, named load-more action, focused new item, partial results with retry. | People can compare two sources without losing their place. |
| Reviewed guide | The action followed a long output. Saving was lost when a generic section was removed. | Provider and access, outcome, audience, task choices and action, dated example, next step, caveat, technical reference and export. | A person can decide whether the example fits before reading a schema. |
| Prepared API | The URL, fields and response could be separated by a long scroll. | Method and current URL, editable inputs with Run, response beside them on wide screens. Code follows current values. | A changed field should have an obvious, attributable effect. |
| Output | Tables can drop nesting, nulls, keys and units. | JSON first when the response is JSON. Offer Table or Reading where supported. Keep SVG, XML, CSV and text in their native form. | The primary output should be usable as returned. An excerpt is labeled as an excerpt. |
| GitHub Readme Stats | Stars obscured both the purpose and maintenance risk. | Outcome for a profile owner, maintenance warning, saved SVG, username editor, explicit preview, copyable embed, source and successor. | The useful artifact is an image. Its limits affect whether it belongs in a project. |
| Public manual URL and POST | An empty GET form implied there was a prepared endpoint. | Provider first. Expand a custom public URL form on demand. Keep the approved browser POST workflow separate. | Prevents accidental calls and distinguishes browser restrictions from provider errors. |
| Provider-only and restricted | Provider links were repeated and a missing endpoint could look like an integration. | Scope, access or partner conditions, one documentation or signup path, then fields and reference. | A clear handoff is more useful than a guessed live request. |
| Registry and metadata previews | A trial could return a catalog entry. Its static example URL remained visible after edits. | Warn before Run, show the current request once, move attribution and schema below. | The person knows what success will mean before sending. |
| Indian OGD records | A generic portal link obscured the public field lookup. | Open the listing-specific metadata link, explain credentials, then provide the record template. | A developer can inspect the fields before applying for access. |
| Satellite products and linked records | A product page can lead to many related files and services. | Identity, coverage and known period, approved preview where available, regional downloads, linked records, reference. | Exact product and region matter. Never substitute an unrelated sample. |
| Sources and coverage | Technical implementation led the modal. | Coverage, limits and prepared requests, then verification, filter semantics, library and licensing disclosures. | Users can tell what was checked without scrolling past the implementation. |
| Card library and artwork | Mode switches erased searches. The filter had a stale label. | Separate listings and illustration filters, count, gallery or cards, route back to the filtered library. | Inspection stays available without cluttering search. |
| Archived links | Excluded records could look current. | Show a visible archive notice before the entry and a replacement when a current identifier exists. | Preserve references while keeping them out of active results. |
| Save guide and terms | The save control disappeared on reviewed pages. | Save the chosen task and access notes. Keep the existing consent step for guide exports. | Directory resale restrictions and downstream provider terms have different scopes. |
| Plain HTML and machine access | An individual HTML record had no directory or no-script entry. | /items lists reviewed records with a GET search. Link each guide to its interactive and structured forms. /api/v1/items and /api/v1/search expose the reviewed subset. | People and agents should be able to identify the scope and source of a claim. |
| Errors and offline | A failed startup could repeatedly reschedule a query. Invalid links could open the first item. | Stop failed initialization, offer reload, report invalid records, preserve usable results and distinguish saved output from live requests. | A blank or unrelated response destroys trust. |

## Layout contract

Use the monochrome Register Mark and Space Grotesk for identity. Inter carries the explanation, with JetBrains Mono reserved for machine content. On a white canvas, 1px rules keep results readable. Color carries evidence about access, method, export readiness or actual responses. Inputs and outputs share a row at 900px and above. Keep the current query available, respect reduced motion and preserve arrow-key entry navigation.

## What to measure next

| Decision | Proposed acceptance check | Guardrail |
| --- | --- | --- |
| Is search clear? | In a moderated first-use study, at least 8 of 10 people should find an appropriate record within 30 seconds. | Ask them to explain the choice. A fast wrong click is a failure. |
| Is access clear? | At least 9 of 10 should distinguish a saved response, a metadata-only request and a live data request. | Count mistaken claims that a keyless catalog means free data. |
| Can people use it? | At least 8 of 10 should change a field, run a prepared example and copy the relevant value without help. | Separate provider outages from form errors. Test by keyboard and phone. |
| Can agents use it? | All reviewed links should resolve to corresponding stable identifiers, operations and examples. | Preserve explicit unknowns and the boundary between a reviewed record and an unreviewed listing. |

These are proposed targets. No live user study or user tracking was added. Test with a real screen reader, multilingual search and a slow or interrupted connection before treating this as a completed accessibility or performance evaluation.

## Implementation map

The active sources are in [source/journey](source/journey) and [source/app/web](source/app/web). Start with [DESIGN.md](DESIGN.md) and [system.css](source/journey/system.css). Search behavior lives in input.js, browse.js and explore.js. Result cards share result.js. Guide and preview flows use guide.js, readme_stats.js, preview.js, expansion/catalog.js, direct.js and editor.js. The library uses library.js. Plain HTML and JSON routes live in serve.py. The online assets and standalone HTML are generated by build.py.

## Verification record

**Automated checks** · The test suite covers the search examples and input composition, typed and fuzzy queries, link and facet state, identifiers, generated cards, the 12 guide records, pilot search and HTML, JSON-first behavior and endpoint restrictions. The catalog verifier counted 11,840 active API listings and 1,011,650 active datasets across 196 expansion pages. The generator checked 184 illustrations. The nine satellite presets and the token contrast and reference checks also passed. The rendering tests include archived entries, so their totals are higher than public results.

**Browser walkthrough** · On localhost, Groundwater returned 27 APIs and 222 datasets. Quarterly groundwater levels opened with dated JSON. Changing Rows to 2 and running the Rajasthan request returned HTTP 200, the success flag and a limit of 2 in JSON. Back restored the query. At 320, 360 and 390 CSS pixels, the sampled mobile layouts fit the available width. The country list kept both count labels, and clearing the draft then pressing Escape restored the previous query and tab.

- Opened all twelve reviewed guides from Explore using Enter and again using pointer clicks. Every final URL matched its card link and all twelve exposed JSON metadata. Ten guides have saved JSON excerpts. AGMARKNET shows documented fields and GitHub Readme Stats uses SVG. Neither invents a JSON response.
- One early automated click intended for Open Library displayed Frankfurter. The direct route, a repeat of the adjacent navigation sequence and both complete URL comparisons passed. I could not reproduce the mismatch. Retest during slow scrolling on a touch device.
- Selected a water-quality dataset suggestion using the arrow keys and Enter. Checked the Zenodo handoff, the Diglipur map-image action and the River Pennar public metadata link with its separate keyed records template.
- Verified the maintenance warning and export consent dialog for GitHub Readme Stats. Closed the dialog before accepting terms. Checked a missing query, the Sources dialog, the archive notice and replacement for a TED record, return to the archive and the Artwork view.
- Searched the plain HTML directory for weather, opened the one matching Open-Meteo record, then followed its interactive guide link. Switched to the rain forecast task and checked that JSON stayed selected.

**Follow-up static scan** · With the new stylesheet included, Genjutsu examined 26 journey files and six base web files. Both outline warnings were cleared. The scanner still identified 36 hover rules and six timer patterns across both scans. The base directory in isolation still lacks a motion guard. The shipped stylesheet includes the shared reduced-motion rule. These checks suggest specific areas for human review. They cannot certify interaction quality.

**Boundaries** · No individual data provider was audited for correctness. One external live request cannot establish reliability across the index. The interface covers all listing templates, while twelve records have hand-reviewed task guides. A physical mobile device, a real screen reader, an OS-level reduced-motion walkthrough, rate-limit behavior, hostile network conditions and consented file downloads remain outside the checks above.
