# Compliance implementation handoff

**Draft for staging and review · India-first · product baseline `9968f812`**

The terms, source notices and private report instructions are proposed copy. Product and engineering own the implementation and deployment. Compliance owns draft wording, source-decision criteria and release evidence. The operator approves publication, provider actions and the handling of reports. Link the implementing PR here or against [decision C-06](README.md#decisions-and-release-evidence) so reviewers can follow the same decisions.

## Static terms and contact routes

| Work | Acceptance evidence |
| --- | --- |
| Publish the approved public section of [Terms of Use](terms-of-use.md) as a static versioned page. Suggested paths are `/terms` for the current version, `/terms/versions` for the approved version history, `/terms/versions/<id>` for each archived version, and `/privacy` for the approved [Privacy Notice](privacy-notice.md). | Operator details, policy version and effective date match the approved copy. Both the interactive site and script-free directory and guide pages link to the current pages. Draft approval notes and unresolved placeholders are excluded from generated public pages. Prior versions remain accessible from the current page when they exist. |
| Use a site-wide private report entry point at the suggested `/report` path. Link it from terms, privacy, directory, guide views and individual records where feasible. Adapt the existing Privacy panel and script-free templates. | A reporter can reach the live channel without signing into GitHub. The report link preserves a stable public listing ID when appropriate. Public GitHub issues are identified as suitable for public suggestions only. |
| Publish the date and summary of policy changes. For a feature that calls for affirmative assent, record just the policy version, action and minimum evidence to prove acceptance under the approved design. | Ordinary catalog browsing keeps its existing access model. Cases such as a future account, provider agreement or paid transaction receive a separate operator review of presentation and assent. Cookie or data-processing choices are handled under the applicable privacy controls. |

## Source notices and rights decisions

Use the [source notices and example copy](source-notices.md) and [catalog governance](catalog-governance.md). The public output is derived from the operator-approved source or record decision. Give separate decisions to factual references, any fields reproduced in search or machine feeds, stored samples, exact live operations, and exporting their results. Keep the source's own terms version and the operator's decision version independently traceable. The record may inherit field-specific decisions from a documented source cohort. A conflicting record-level restriction takes precedence. Technical ability, access labels and a successful test are separate from the approval evidence.

| Work | Acceptance evidence |
| --- | --- |
| Render source, credit, license scope, access conditions and review date on source and detail views. | A visitor can distinguish licensed catalog metadata, provider endpoint conditions, underlying data and saved or synthetic examples. Unknown rights display as unverified. The accessible label and source link remain available without scripts. |
| Apply the same decisions at build and runtime. Gate public outputs before generation and gate live and export entry points before enabling them. | A held action has no enabled button or alternate route through a deep link, alternate page, preview asset, callable endpoint or public shard that performs or distributes the held action. Review a copyable live request separately from a synthetic illustration. A verified official reference remains available only when approved for that scope. Disabling a live operation preserves provider documentation and any separately approved static illustration. |
| Attach credit and conditions to portable artifacts. Use embedded metadata or a required license/credit companion file according to the relevant grant. | Review a detached export on its own. The preservation check covers the full MIT copyright and permission notice where applicable, CC attribution, source and adaptation disclosure, and the correct indication of whether an export is metadata or actual provider data. Blanket site language preserves rights independently granted by the applicable source license. |
| Before a live action, tell the visitor the actual destination, what inputs leave the browser, and the relevant restrictions. Honor client identification, access credentials and rate limits. | Browser network evidence confirms the chosen approved provider and permitted request behavior. A redirect, changed provider term, wrong credential model or unsupported identification fails the release check. Apply the decision to user-editable browser requests and any future relay separately. |

**Suggested staging checks**

1. Google Dataset Search Version 1 (`dataset_metadata_2020_08_17.csv`) can display its verified CC BY 4.0 metadata grant and attribution. Conditional publishing still requires the import match and approval. A DOI click remains an external provider link.
2. A Hugging Face record with unresolved redistribution rights renders only the approved reference mode and leaves the held batch fields outside newly generated exports. A provider card’s license tag cannot promote the cohort to approved.
3. An AGMARKNET listing shows that a provider key is required and preserves its exact resource link. A second Indian government record with the same stored source UUID does not inherit AGMARKNET's notice or grant.
4. An API Setu archive example, a CoinGecko test and a held saved response exercise different gates. Approved historical references, absent credential authorization and withdrawal of a recorded payload must produce distinct results.
5. A separated API CSV or dataset shard preserves the notices required for the exact licensed fields it contains. A withdrawn item stays suppressed after a normal provider re-import and a clean rebuild.

## Private intake and case operations

Implement the [private grievance process](private-grievance-process.md) against an operator-approved private mailbox or form first. A more elaborate case system can follow the same routing and privacy requirements. Keep case contents, restricted source evidence, complainant identifiers and hosting/logging records in the approved private system. Public implementation PRs can use synthetic fixtures and redacted case IDs.

| Work | Acceptance evidence |
| --- | --- |
| Assign a duty owner and backup. Enable acknowledgements, a case reference, private replies and escalation. | End-to-end fixture report reaches the correct reviewer, generates the correct acknowledgement, and can be followed up without revealing the reporter's identity. Reject unexpected attachments or collect them through a separate approved channel. |
| Route privacy, rights, provider restrictions, court/government notices and security incidents explicitly. | Time starts at receipt, applicable clock and authority are recorded separately, and urgent items can reach a responsible operator outside ordinary queue hours when required by the operating plan. A statutory officer title is displayed only when assigned and applicable. |
| Exercise a narrow withdrawal and a later restoration in staging. | Check rendered HTML, packed `/records/` assets, metadata, API parts and dataset shards, manifests, sitemaps, direct tester routes, downloadable offline bundles, stored samples and old controlled deployment/cache paths. Preserve a restricted evidence copy any hold requires. Record any copies outside operational control and route them to the owner. |

## Publication gates

- **Operator and counsel** confirm legal publisher details, applicable statutory roles, published contact information, effective date and approved terms version. Verify the privacy notice against the deployed request and report flows and approved retention and access decisions. Keep placeholder contacts out of public releases.
- **Source reviewer** approves each action, its source evidence, restrictions and credit. Reviews that remain open stay pending. Apply any access reduction only through the operator-approved release and verify it against both the normal interface and generated outputs.
- **Product and engineering** validate the staging fixtures and record implementing PR, deployment revision, acceptance evidence and any release-specific exceptions in the decision register. The staging flow uses synthetic reports and no real complaint evidence.

Production references include the [static publisher](../../publish.py), [host routing](../../vercel.json), [directory templates](../../discovery_pages.py), [bulk feed generator](../../discovery_feeds.py), [Privacy panel](../../source/journey/home.js) and [hosted browser request code](../../preview.js). Recheck the deployed revision and configuration before enabling user-facing behavior.
