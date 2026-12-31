# Common Indices privacy notice

**Draft for operator and counsel review.** Text in brackets requires confirmation before publication. This is a template for informational purposes. Consult with a qualified attorney for legal advice specific to your situation.

## Proposed website copy

**Effective date:** [Effective date]

[Legal operator name and address] operates Common Indices at commonindices.com. Contact us about privacy, your information or a listing through the [private grievance form]({{PRIVATE_REPORTING_URL}}).

### Browsing and searching

Our hosting provider, Vercel, receives the information needed to serve and protect the site. This can include your IP address, browser information, the address requested and the time of the request. [Insert confirmed information about hosting logs, operational purposes, any other monitoring providers or tools, and retention periods or criteria.]

The main catalog searches in your browser. Search terms and filters can appear after the `#` in the page address. Your browser can keep that address in its history, and anyone you share it with can see the terms and filters it contains. Use public search terms and leave out passwords, API keys and private information.

Common Indices can store up to three recent suggestions from its list of recognized public topics, along with your choice of results view, in your browser. You can use **Clear recent** in the search menu to remove those suggestions. Clearing the site's data in your browser also clears the saved view preference. [Reflect any changes to these features, retention, or controls before publication.]

### Trying an API

When you run a supported request on the website, your browser contacts the API provider directly. The provider receives the request and any values it carries, such as coordinates or a public username, as well as ordinary connection information such as your IP address. Your browser displays the response. When you copy or download a response, the copy goes to your clipboard or device. Use public or example values and keep credentials, personal data and confidential material out of requests. The provider's own privacy notice applies to its handling of your request. Its practices may also apply if you open an external link or run copied code.

### Catalog sources and feedback

Our public catalog can reproduce names or public account handles from provider documentation and public catalogs to identify and credit a source. To ask us to correct or remove personal information in a listing, use the [private grievance form]({{PRIVATE_REPORTING_URL}}) with the listing link and enough detail to identify the issue.

The suggestion and issue links take you to GitHub. A GitHub post can be visible to others, including its contents and your account name. Use the [private grievance form]({{PRIVATE_REPORTING_URL}}) for a private concern. The form asks for your name, email address, optional phone number, reason and message. We use those details to review your concern and follow up privately if needed. [Insert confirmed recipients, retention periods or criteria, and any additional contact information required by law.] [GitHub Privacy Statement](https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement)

### Your choices and rights

Use the [private grievance form]({{PRIVATE_REPORTING_URL}}) to ask about the personal information we handle, request a correction or raise a privacy concern. Depending on the law that applies, you may also have rights to access, delete, restrict, object to, or receive a copy of your personal information, and to complain to a privacy authority. [Add applicable rights, how to exercise them, withdrawal of consent and appeal procedures where applicable, and the relevant privacy authority or representative details.]

[Add the applicable purposes and legal bases for processing, service provider categories, processing locations, and international transfer safeguards and how to obtain them. If the operator uses information in other ways, disclose the specific practices and controls here.]

## Internal release verification

Evidence baseline is tracked `origin/main` at `4ba4677`. A read-only source review confirmed the design below. The production response and Vercel dashboard settings remain unverified in this review. Recheck against the deployed commit before approving public copy.

| Flow | What the release source shows | Evidence to collect before approval |
| --- | --- | --- |
| Site delivery and telemetry | Vercel builds a static site, including hosted catalog and metadata routes. No analytics beacon, error reporter or advertising script was found in the reviewed first-party entry points. The build ships a Search Console verification file. | Verify the actual host and deployment ID, network calls on a fresh production visit and search, cookies set by responses, edge/firewall logs, Analytics, Speed Insights, third-party integrations and log drains. Record actual data fields, access, recipients, retention/deletion and hosting locations. Confirm Search Console usage, exports and its distinction from in-site tracking. [Vercel Logs](https://vercel.com/docs/logs) · [Vercel DPA](https://vercel.com/legal/dpa) · [Google Search Console reporting](https://support.google.com/webmasters/answer/7576553) |
| Search and browser storage | The homepage puts `q` and filters in a URL fragment and uses browser history. It stores three allowlisted topic labels under `ci.recent-topics.v1` and the display preference under `common-indices.result-lens`, with no code-defined expiration. The hosted guide generator removes the local preview's server-side search form. | Test the normal search, topic clearing and saved view in a clean profile. Determine whether and when the site may read and write each key in intended markets. Record the applicable exemption or deploy the required controls before relying on one. [EU ePrivacy Directive, Article 5(3)](https://eur-lex.europa.eu/eli/dir/2002/58/2009-12-19/eng) · [ICO guidance on storage and access](https://ico.org.uk/for-organisations/direct-marketing-and-privacy-and-electronic-communications/guidance-on-the-use-of-storage-and-access-technologies/how-do-we-comply-with-the-pecr-rules/) |
| Live requests and preview | Hosted code makes direct provider requests for supported browser actions, omits browser credentials on those fetches, and uses no referrer. The `/api/try` relay in `serve.py` listens through the loopback-only development server. Static `/api/v1/items` routes serve directory metadata. | Test each supported production path with public example inputs. Confirm there is no hosted relay or request/response persistence. If a relay is ever added, reassess notice, logging, vendor roles, retention, and handling of potentially sensitive data before activation. |
| Issue reports and catalog names | Site links open GitHub issue submission. Public catalog pages and feeds can include individual provider names from public records. | Confirm GitHub issue visibility and the private intake channel. Assign ownership for requests about both visitor data and catalog/source data. Review contact information and example records across HTML, JSON and compressed exports, and test that an approved removal propagates to caches and generated artifacts. |
| Legal operator, transfers and retention | The reviewed source gives no confirmed privacy operator, monitoring contacts, approved retention schedule or hosting/transfer controls. | Record the legal operator and contact, intended audience, vendor contracts and roles, processing locations, retention for each data flow, and escalation owner. Test the private form, its restricted destination and the case-handling process. Publish the approved notice from the existing Privacy entry point and make it reachable from script-free directory and guide pages. |

Tracked evidence includes [Vercel configuration](../../vercel.json), [static publisher](../../publish.py), [guide publishing](../../discovery.py), [hosted and local tester](../../preview.js), [loopback server](../../serve.py), [homepage search](../../index.html), [search suggestions](../../source/app/web/input.js), [view preference](../../source/journey/browse.js), [existing Privacy panel](../../source/journey/home.js) and [public directory templates](../../discovery_pages.py).

### Jurisdiction decisions

- **India.** Record where digital personal data is processed and whether Common Indices offers services to people in India. Check current duties and staged commencement of the DPDP Act and Rules on the release date. Assess privacy notice, grievance, rights, breach and child-user duties against the actual flows. [India Code DPDP Act](https://www.indiacode.nic.in/indiacode/handle/123456789/22037?view_type=browse) · [Commencement notification](https://egazette.gov.in/WriteReadData/2025/267647.pdf) · [DPDP Rules](https://www.meity.gov.in/static/uploads/2025/11/53450e6e5dc0bfa85ebd78686cadad39.pdf)
- **EU/EEA and UK.** Check establishment, offering services to people in these markets and behavioral monitoring. If applicable, document the lawful basis per purpose, recipients, retention, representative or DPO if required, complaint rights and transfer mechanism. For personal data copied from other sources, document the applicable indirect-collection notice requirements and any exception. [EU GDPR, Articles 3, 13–14 and 44–49](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/) · [EDPB territorial-scope guidance](https://www.edpb.europa.eu/our-work-tools/our-documents/guidelines/guidelines-32018-territorial-scope-gdpr-article-3-version_en) · [ICO privacy notice guidance](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/individual-rights/the-right-to-be-informed/what-privacy-information-should-we-provide/)
- **United States and other intended markets.** Confirm operator structure, target markets, data volumes, advertising or data-sharing uses, and audience. Check relevant state privacy law thresholds and rights and assess COPPA if the service is directed to children under 13 or the operator has actual knowledge of collecting their personal information. Review other laws as targeting, features and audiences change. [California Privacy Protection Agency FAQ](https://cppa.ca.gov/faq) · [FTC COPPA guidance](https://www.ftc.gov/business-guidance/resources/complying-coppa-frequently-asked-questions)
