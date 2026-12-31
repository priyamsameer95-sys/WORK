# Common Indices compliance plan

**Status:** Draft for operator review. This folder is the project’s working record for compliance requirements and decisions. The Terms of Use, Privacy Notice, source notices and private report instructions are draft copy for review. Use the implementation plan and the open decisions below to stage the approved website changes. Common Indices is currently free and non-monetized.

## Documents

| Document | Use |
| --- | --- |
| [Terms of Use](terms-of-use.md) · [Review PDF](Common-Indices-Terms-of-Use-Draft-v2.pdf) | Detailed India-first terms with the current free service model, provider rights, safeguards, and statutory remedies. |
| [Privacy Notice](privacy-notice.md) | Visitor-facing copy and a verification checklist for hosting, browser storage, direct requests and reports. |
| [Source-specific notices](source-notices.md) | Draft disclosure text for provider records, tests, samples and exports, with conditions for release. |
| [Private grievance process](private-grievance-process.md) | Draft public reporting instructions and operator workflow for intake, statutory routing and withdrawal. |
| [Catalog governance](catalog-governance.md) | Source evidence, metadata and sample rights, tester eligibility, corrections and withdrawals. |
| [Implementation plan](implementation-plan.md) | What the site will show, when changes can start, and the checks before release. |

## Scope and ownership

The current scope is API and dataset discovery, documentation, public metadata feeds and selected read-only API tests. Use the [catalog coverage notes](../../Catalog-coverage.md), [release build](../../publish.py) and [hosting configuration](../../vercel.json) to check what the site actually serves. The 22 December 2026 product baseline `9968f812` supports browser-to-provider requests on the hosted site. The repository also contains a local preview relay. Review any proposal to host a relay as a change to the data flow. Discovery pages, feed exports, stored examples and direct tester requests each need their own evidence.

| Owner | Responsibility |
| --- | --- |
| Operator | Confirm legal identity, service contact, intended markets and service model. Approve policy versions and assign a reviewer and backup for reports. |
| Compliance | Own this folder. Maintain drafts and decision status, review new sources and processing changes, and provide acceptance criteria to the product team. |
| Product and engineering | Own site copy placement, UI, tooling, hosting configuration, test execution and deployment. Confirm the shipped behavior before release and record the evidence in the implementing PR. |
| Catalog maintainer | Maintain provenance and attribution, review imports and tester presets, and carry out corrections and withdrawals. |

Use `docs/compliance/` in the shared `WORK` repository for policies, criteria and redacted outcomes. Link implementing PRs from the relevant decision below. Before taking ownership of a change, check active PRs and the other workstream for current ownership. One PR owns each change. Keep personal reports, contact details supplied by reporters, restricted provider correspondence and dashboard exports in an operator-approved private system. Reference those records in GitHub with a case or evidence ID when needed.

## Decisions and release evidence

| ID | Status | Decision or confirmation | Evidence to record | Owner |
| --- | --- | --- | --- | --- |
| C-01 | Open | Identify the legal operator and establishment, confirm intended launch markets and name the people who approve policies and handle reports. | Approved operator details, public contact, primary and backup assignees, and dated applicability review. | Operator |
| C-02 | Open | Confirm deployed data flows and retention. Cover CDN/access logs, platform analytics and integrations, search URLs and browser storage, provider requests, and complaint handling. | Hosting configuration reviewed in production, browser network/storage observations for browse and test actions, and retention/access decisions for each data flow. | Engineering and operator |
| C-03 | Open | Approve policy text, version, effective date and legal review for the actual service and markets. | Replace placeholders, confirm applicable rights and required notices, and record approved policy version and date. | Operator and compliance |
| C-04 | Open | Review sources already in the index, starting with copied material, saved responses and live tests. Assign evidence and a status per source, action and exception. | Initial register with priority sources, decisions on uncertain cases and ownership for the remaining review. | Catalog maintainer and compliance |
| C-05 | Open | Establish private intake for privacy, rights and abuse reports and test the ability to suppress a listing or disable a request. | Verified private form and destination, access and retention settings, named owner/backup, redacted routing test and a withdrawal exercise. | Operator and engineering |
| C-06 | Open | Publish the approved policies and connect them to the places where people need them. | Implementing PR and release link with policy version, accessible navigation from interactive and script-free views, provider notice before supported tests, and a tested private reporting link. | Product and engineering |

## Order of work

1. Resolve C-01 and verify production behavior for C-02. Compare the current Privacy panel and public GitHub issue links with what the site, hosting and providers actually do. Review the draft terms and notice against this evidence.
2. Start C-04 with curated guides, saved response excerpts, callable requests and the largest bulk sources. Use source-level evidence for shared fields and exceptions for item-level restrictions. Record separate decisions for a reference, redistributed content and running an operation. Triage claims of private data, exposed credentials and restricted material first.
3. Establish and test the private intake in C-05. For a withdrawal, trace the same record or source through generated HTML, browser catalog assets, item JSON, bulk shards, manifests, sitemaps, tracked exports, cached and older deployments, and any saved sample. The hosting configuration gives `/records/` assets long cache lives, so verify the affected content from both fresh and previously issued URLs where feasible. Document any exposure that persists and escalate it to the operator.
4. Close C-03 before C-06. Use the [implementation plan](implementation-plan.md) to stage the flow with synthetic reports after the current product detail-page work is complete. After approval, have the product workstream publish the approved wording and links, then record the version, implementing PR, deployed behavior and outstanding catalog exceptions here. Keep the existing product PR cadence for UI/engineering changes.

## When to reopen the review

- A new data source, mirror, spec import, saved response, executable preset or materially changed provider term reopens the applicable catalog permissions. Close the impacted action if its approval evidence has expired or been withdrawn.
- Accounts, telemetry, durable provider-response storage, a hosted relay, private uploads, self-service publisher listings, paid plans, commissions or payments reopen the service and privacy review before release. Determine as relevant who receives personal data, how the new feature is contracted for, and whether new hosting, consumer or platform obligations apply.
- Confirm the operator location, where personal data is processed, intended audience, actual targeting and any behavioral monitoring before deciding applicable privacy regimes. Review GDPR territorial scope and notice duties where relevant. [EU GDPR, Articles 3 and 12–14](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A32016R0679)
- Assess whether the service comes within India’s DPDP framework and check which provisions apply on the planned release date. The notified core obligations are scheduled for 13 May 2027. Review current obligations and the relevant role on the release date. [MeitY date confirmation](https://www.pib.gov.in/PressReleaseIframePage.aspx?PRID=2336151&lang=2&reg=48) · [MeitY rules and commencement materials](https://www.meity.gov.in/documents/act-and-policies/digital-personal-data-protection-rules-2025-gDOxUjMtQWa) · [Gazette commencement notification](https://www.meity.gov.in/static/uploads/2025/11/c56ceae6c383460ca69577428d36828b.pdf)
- If the service begins storing and publicly disseminating third-party submissions, assess its role and territorial scope under relevant intermediary rules. [EU Digital Services Act, Articles 2–3](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A32022R2065)

This is a template for informational purposes. Consult with a qualified attorney for legal advice specific to your situation.
