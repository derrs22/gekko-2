# Gekko 2 web demo

The public site serves the interactive dashboard and a fictional practice lesson.
The paper simulator, provider connections, model calls and journal run in a
local copy. The demo build disables bridge requests and serves a Content Security
Policy that restricts connections to its own origin.

The public demo is served on [Firebase Hosting](https://gekko2-paper.web.app)
with Spark. This repository includes the matching configuration for a
Cloudflare Workers Static Assets mirror. Static asset requests on Cloudflare
are free and unlimited.
On Firebase Spark, exceeding the free monthly transfer allowance can pause
Hosting until the next month.
[Firebase Hosting quotas](https://firebase.google.com/docs/hosting/usage-quotas-pricing)
· [Cloudflare Static Assets pricing](https://developers.cloudflare.com/workers/static-assets/billing-and-limitations/)

## Build a release

Use Python 3.11 or newer and Node.js 24. From a clean clone, leave
`NEXT_PUBLIC_GEKKO_DEMO` unset for the local build.

```sh
cd dashboard
npm ci
npm test
npm run lint
npm audit --audit-level=high
npm run build
cd ..
python -m tools.build_hosted_demo
```

The second build writes `dashboard/out-web`. Its download includes the separately
built local dashboard, Python source, launch instructions and a SHA-256 checksum
beside the ZIP. If the source repository is public, set
`NEXT_PUBLIC_GEKKO_SOURCE_URL` to its HTTPS URL before building the web demo to
show the source link. Both builds use public assets and dependencies.

## Publish a verified build

Use the account that owns the dedicated Gekko 2 sites. Confirm Firebase billing
is disabled. Both commands target the same static output.

```sh
npx --yes firebase-tools@15.28.2 deploy --only hosting --project gekko2-paper --non-interactive
npx --yes wrangler@4.171.1 deploy --config wrangler.json --dry-run
npx --yes wrangler@4.171.1 deploy --config wrangler.json
```

After each deploy, open the home page and complete the practice lesson.
Check the download on the hosted page and compare its SHA-256 with the file
alongside it. Verify that the hosted Download page has no pairing or provider
forms. Keep a copy of the previous verified build for rollback. GitHub Actions
checks changes on standard public runners. Hosting publishes are run by a
maintainer from a verified build with their own provider sign-in.
