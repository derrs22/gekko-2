# Contributor and redistribution preparation — 2026-10-09

This prepares the local source-review package for contributions. It does not
publish a repository, clear redistribution rights or activate any provider.
The accepted dark/light workspace and paper execution code are unchanged.

## Contribution path

[CONTRIBUTING](../CONTRIBUTING.md) now provides concrete clean setup and check
commands for both the standalone archive and checkout. It references shipped
guides instead of the private owner blueprint. Packaging requires LICENSE and
NOTICE, and its regression verifies notice bytes, private/runtime exclusions,
per-file hashes and relative documentation links. A missing LICENSE stops archive
creation before an unlicensed archive can be written.

The [prepared workflow](../.github/workflows/ci.yml) runs supported Python tests,
package construction, locked frontend installation, behavior tests, lint, type
checks, production export and a complete dependency audit. It targets standard
Windows and Ubuntu runners with Python 3.11 and Node.js 24. It has no provider
credentials, order submission, deployment or automatic publication steps.

Jobs skip private repositories; no artifact uploads or dependency caches are
configured. Standard GitHub-hosted runners for public repositories are free
under the current [GitHub Actions billing policy](https://docs.github.com/en/billing/concepts/product-billing/github-actions).
The workflow uses read-only repository permissions, disables persisted checkout
credentials and pins official actions to verified full commit identifiers,
following [GitHub's security guidance](https://docs.github.com/en/actions/reference/security/secure-use).
Untrusted contributions use ordinary pull-request events, not privileged events.

The workflow is prepared locally and has not run on GitHub. Its complete audit
will fail while the known high development dependency advisory remains. Do not
treat successful behavior/build checks as an audit waiver or remote verification.

## Dependency evidence

The npm inventory now preserves the complete original README files for the two
reviewed package/version pairs containing their license text. Exact content
hashes guard against changed text; other README badges and links are not accepted
as notices. Original file contents and hashes are retained without extracting or
rewriting their license paragraphs.

The optional Python research inventory is separate from npm. It follows installed
requirements and selected extras, applies environment markers, checks versions,
and preserves original wheel notice files including nested vendor/build texts.
It never imports OpenBB or contacts a provider. This is evidence of the local
resolution, not a transitive dependency lockfile or license clearance. Package
metadata with no notice text remains an explicit gap. See
[asset and dependency scope](PUBLIC_ASSETS.md).

The frontend inventory contains notices for 428 of 491 installed locations;
63 still lack texts. The separate research inventory contains 59 distributions,
54 with notices and five explicit gaps. Its 80 original notice-file hashes were
verified against the installed files. One versioned FreeType vendor text uses
Latin-1; the published text records that source encoding and original byte hash.
Notice exports now preserve source line endings on Windows. The actual copied-CLI
regression failed before the correction and passed afterward. All 80 Python and
430 npm source notice texts/hashes were verified against raw output bytes; neither
combined file contains doubled carriage returns.

## Local verification

The corrected standalone source installed with only the test extras in a second
fresh Python 3.11 environment outside the checkout. All **317 supported tests**,
`pip check`, explicit SDK-absence verification and source-package reconstruction
passed. The first clean run exposed two HTTP fixtures relying on the owner's
installed SDK. Both now explicitly select a fictional Finnhub connection and
prohibit news transport calls. Production readiness gates were not weakened.
Original failed-run evidence remains separate from the passing retry.

The final bundle/notice fixtures pass **12 focused tests**, including the Windows
export correction. The final package is
`gekko2-source-review-20261009-contributor-final.zip`: all content hashes,
private/runtime exclusions and package-local documentation links are verified.
Compared with the fresh 317-test candidate, final differences are documentation,
notice formatting and focused-tested contribution tools/regressions. Raw local
evidence is saved under `dist/contributor-setup-20261009-retry/` and the final bundle
verification record; temporary paths and logs are excluded from the archive.

Workflow YAML, public-runner guard, full action pins, read-only permissions,
credential/cache settings and required audit step were checked locally. The
refreshed complete audit reports seven high entries, all development-only lockfile
locations; it returns a failing status. The previous 44-test frontend,
TypeScript/lint and production-export evidence remains applicable: all 64 frontend
files and 37 core/runtime packaging files match the
[verified installation checkpoint](RELEASE_CHECK_20261009.md).
Remote Ubuntu/Windows jobs and another person's computer are still unverified.

Publication still needs real user-owned provider/model acceptance, independent
computer acceptance, maintainer redistribution review, a private security contact
and the chosen repository destination. The current upstream development advisory
remains an explicit release gate. See [release readiness](RELEASE_READINESS.md).
