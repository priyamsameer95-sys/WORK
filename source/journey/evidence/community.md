# Community documentation review

The website reads `community.json` during packaging. It never runs the collectors, reads the private cache, or sends API requests based on this file. The existing tester owns live request permissions.

## Coverage before optional editorial and archived-spec substitutions

There are 2,730 stable community API IDs. At least one public document was retrieved for 2,122 of them. After filtering, 1,593 listings use provider reference material or project README sections, 150 use linked specifications and 35 use public JSON field names. There are 344 retrieved records without suitable structure, 364 restricted or unsupported links and 244 unavailable references. These last three groups have an explicit reason and require further research.

Across the sources there are 866 listings with at least one operation, 230 field explorers, 680 guide topic selectors and 2 saved excerpts. The extractor retained 2,703 example operation paths. A topic indicates a section in a guide. It does not certify an endpoint, a successful API call, or a right to reuse that operation. A JSON field list comes from an example or response and can be incomplete. Record-level fields can cover multiple operations. The extractor only associates a field with an individual operation where the documentation ties them together.

Twenty-four profiles were reviewed against the saved source and carry digest checks. A changed source requires editorial review to restore that overlay. Three additional profiles in `community_direct.json` were manually written from the linked public documentation for Razorpay IFSC, FoodData Central and OpenAlex. Their dates record the editorial check. All other facts were processed programmatically and require sampling before release.

## Maintenance

Run `python3 -B community_check.py` from this folder for offline checks. The catalog and final JSON are sufficient. To refresh from the original sources in the same workspace, run the following steps in order. Network steps are deliberately separate from the build.

1. Run `python3 -B community_fetch.py` for the listed URLs. The collector validates public HTTPS destinations and redirects, observes robots rules and limits requests per host. Optional `--retry-timeouts` makes a single retry of previous timeouts. An unavailable robots file can prevent document collection.
2. Run `python3 -B community_supplement.py` to check visible same-provider references. If the original public-apis README snapshot is present under `work/public-readme-metadata.json`, exact title matches can also recover providers previously referenced only by a category link. Only their HTTPS equivalents are considered.
3. Run `python3 -B community_extract.py` to extract inert names, paths and short reference headings from the saved responses. Published links in interactive documentation can contribute a static schema or endpoint menu. Provider scripts are never executed. Run `python3 -B community_refs.py` for one additional reference pass, then extract again and run the offline checks.
4. Review changes and sample provider references, especially operations with placeholders, listings with several API products, topic-only pages, rebranded providers and redirects. The app packaging stage may add a separate provider specification or reviewed listing.

The restricted `work/ci-community/` directory sits outside the publishable project. Its `attempts.json` is the per-ID audit trail of references, outcomes, dates and available body digests. Gzipped source snapshots are private working files. Do not copy them into the repository, release bundles or public pages. These caches are reused across runs. For a full refresh use a fresh workspace or retain an independent cache for the new snapshot. A fresh run may produce different results as providers change their information or crawling rules.
