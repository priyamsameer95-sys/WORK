# Common Indices policy implementation plan

**Draft for review.** This plan ties the Terms, source notices and grievance form to the same website release so the live pages say and do what the operator approved. Common Indices is currently free to use and is not monetized.

## 1. Wait for the detail-page work to finish

Prepare the draft Terms and PDF now. Start changes to the website after the product team finishes its current combined API detail-page work and confirms which version to use. Build on that version in a staging branch so the policy links fit the final detail layout. Bring the product team back in if the shared templates are still being edited.

## 2. Add three things to the site

| What people see | What the site does |
| --- | --- |
| **Terms of Use** in the site footer, with a **Download PDF** link on the Terms page | Serve readable, keyboard-accessible web text and a selectable versioned PDF from the same approved copy. Use `/terms` as the current page and a versioned PDF path such as `/terms/versions/<version>.pdf`. Show the same version and effective date in both. Preserve published versions at stable URLs when the Terms change. Add an archive listing when a version is superseded. |
| A small **Source & terms** link on every API and dataset detail page | Place it near the provider or source, including in generated pages that work without JavaScript. Open the notice for that listing, with a link to the site Terms. Show the provider and its official terms, the relevant access or reuse limits, and any required credit. Use plain wording when rights are unverified. Keep the general Terms in the site footer. |
| **Grievance** in the footer and a private reporting link from the Terms, Privacy Notice and individual listing notices | Use one page, proposed at `/grievance`, with name, email, optional phone number, a reason selector and a message. Send the report into a restricted queue. Show a reference after the report is saved. The form is one-way. Staff can follow up privately about the case using the details provided. |

## 3. Make the links match actual behavior

- Generate the Terms page and PDF from the approved public text in [Terms of Use](terms-of-use.md). Put the download next to the version and effective date. Check page breaks, legibility, working links, text selection and PDF bookmarks. The current [review PDF](Common-Indices-Terms-of-Use-Draft-v2.pdf) is the draft artifact. Replace it on the public path with the approved version and effective date. Keep legal-review notes and unresolved placeholders out of both public formats.
- Use [source-specific notices](source-notices.md) for the per-listing link. Each notice applies to an exact source and use. A provider may allow a reference while restricting a saved sample, live test or export. Keep restrictions consistent in search, detail pages, machine feeds, exported files and the tester. This release can stage the notice links while a source decision is pending. Pending cases should use the approved unverified or reference-only wording and avoid turning on more data or test access. A file that can travel on its own should carry the attribution its licence requires. Review the existing guide-export resale wording and checkbox against the new Terms. Narrow any restriction to original material where authorised, and preserve independent upstream permissions on credited third-party material.
- Use the [private grievance process](private-grievance-process.md) for the form and case handling. Pick an existing operator-approved private queue if one can receive submissions, control who sees them and support retention and deletion. Give access to a case owner and backup. Use test messages with fictional contact details in staging. If the operator has not selected a private queue, use an explicitly labelled test-only form and keep the live form disabled. A successful receipt must reflect a saved case. On failure, preserve the draft message for retry. Handle retries without creating duplicate cases when an earlier submission was saved.
- Show the data collection purpose next to the form and link to the current [Privacy Notice](privacy-notice.md). Validate submissions on the server. Protect the form from spam, keep report contents and contact details out of page URLs and routine logs, and keep cases out of GitHub issues. The form is the contact route for this draft. If an applicable law requires a named officer or a public contact address, confirm those details before launch.

## 4. Check the staged site before publishing

1. From the homepage, a search result and a generated detail page, reach the same Terms and versioned PDF. Compare the page and the PDF for consistent wording, version, link destinations and effective date.
2. Open **Source & terms** from API and dataset pages on mobile, desktop and without JavaScript where the rendered page supports it. Check examples for documented metadata reuse, provider-only access and unverified reuse. Check one standalone export for required credit and confirm any held use is unavailable through both the page and its direct routes.
3. Submit a fictional grievance without signing in. Confirm the receipt reference, access by the assigned reviewer, and private handling of the reporter's information. Test optional phone, submission failure and a safe retry, keyboard focus for errors, and that report contents stay out of public pages and logs. Confirm review and escalation can be handled privately.
4. Confirm the legal operator, final effective date, approved Terms text, verified source treatment and the functioning private intake. Review any legally required contact details and retention or escalation duties. Publish from the tested release only after these checks and operator approval.

Product owns the site changes. Compliance owns the wording and approved source decisions. The operator owns the private queue and the final publication decision.
