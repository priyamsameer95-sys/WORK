# Common Indices contributions

Open **Contribute** from the homepage and sign in before entering any API or dataset details. Use **My listings** to edit, hide contact details or unpublish. **Sign out** returns to the sign-in page. Anyone can browse community listings at /contribute/listings. They use separate storage from the curated catalog and stay outside the existing sitemaps.

## Local

Install the root Python dependencies in a virtual environment. Build the release with python3 -B publish.py, then run

    python3 -B preview_site.py --port 8798 --contributions-db /path/to/test.sqlite3 \
      --clerk-dev-env /path/to/ignored/clerk-development.env

The ignored key file contains CLERK_PUBLISHABLE_KEY=pk_test_…. With the saved development credential in macOS Keychain, install keyring locally and add --clerk-keychain to test verified address lookup. You can also provide a development CLERK_SECRET_KEY in the server environment. Use fictional listings in the local test database.

    python3 -B -m unittest contributions.test_integration
    node --test contributions/test_session.cjs

## Vercel

Use the existing GitHub integration. The catalog pack and Python dependencies together exceed the standard function bundle size. Keep Fluid compute and `VERCEL_SUPPORT_LARGE_FUNCTIONS=1` enabled for the release branch and production. The Python version is pinned in `.python-version`.

1. Use the Clerk production instance for commonindices.com. Provide CLERK_SECRET_KEY and CLERK_PUBLISHABLE_KEY in Production. Deploy api/auth.mjs first and configure the Clerk Frontend API proxy at https://commonindices.com/auth. Register the callback displayed by Clerk after proxy verification with Google, GitHub and Microsoft. The browser uses the same origin for the SDK, authentication and returning from sign-in. The server verifies sessions using the public keys at https://commonindices.com/auth/.well-known/jwks.json. Production retains its password policy and delegates additional verification to the full sign-in component. Use development keys in Preview.
2. Use a dedicated Neon Free database or branch. Set CI_CONTRIBUTOR_DATABASE_URL or use the linked DATABASE_URL. Preview uses a separate database. The first connection initializes the three contribution tables. The database role needs permission to create them, and the driver requires TLS.
3. Check /contribute/status for database and key configuration, then test /contribute?ci_auth=start with each real provider. Check draft restoration, publication, fresh signed-out public read, edit, optional email withdrawal and unpublication. A successful status check alone does not validate provider callbacks.

## Private reports and administration

Configure `CI_ADMIN_EMAIL` as a server-only production secret containing one Gmail address. Keep it out of the source tree. Use `/admin` on the canonical domain. The sign-in screen uses the site's existing Google connection and authentication proxy. The server checks the signed token, application origin, active session, Google sign-in method, verified primary address and verified Google identity. It pins the Google identity on the first successful owner login. Changing the administrator later requires an explicit identity migration. A contributor login alone grants no admin privileges.

The private contact form and listing reports open a thread in `/requests` using a secure browser cookie. The receipt reference alone cannot open it. Earlier reports stay owner-only. The admin inbox records alerts on new requests and follow-ups. Keep it open or check it regularly. There is no outgoing email service. Verify the requester’s authority before changing visibility or discussing private information. Resolving a case does not change a listing. Hiding an email and unpublishing are separate audited operations.

The visible owner inbox checks for updates every four seconds. A hidden inbox checks once a minute and rechecks when it returns to view. Browsers with Web Locks and BroadcastChannel share polls across tabs viewing the same inbox revision. Only change and expiry signals pass between tabs. Other admin screens retain their 30-second checks. Run `node --test contributions/cases/test_live.cjs` to verify timers, tab coordination and sign-out.

The existing database is extended with private case, event, alert, owner and session tables using the existing schema lock. No public catalogue or sitemap migration is required. A rollback can leave these tables intact. Verify the signed-out gate, then sign in with the approved account and check the inbox and sign-out. Run `python3 -B -m unittest contributions.cases.test_support` and `node --test contributions/cases/test_signin.cjs test_auth_proxy.mjs` before release.

[Clerk production setup](https://clerk.com/docs/guides/development/deployment/production) · [Vercel Marketplace storage](https://vercel.com/docs/marketplace-storage)
