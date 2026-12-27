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

The private ci_reports table is the operator inbox. Check it in the database console or with a read-only role. The public form records requests without sending automatic email. Reply addresses and publication events have no public API. Verify account ownership before acting on privacy requests.

[Clerk production setup](https://clerk.com/docs/guides/development/deployment/production) · [Vercel Marketplace storage](https://vercel.com/docs/marketplace-storage)
