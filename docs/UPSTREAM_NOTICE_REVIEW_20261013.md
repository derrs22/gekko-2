# Additional upstream notice recovery - 13 October 2026

This pass adds three complete original license texts to the existing exact-version
[source manifest](UPSTREAM_NOTICE_SOURCES.json). The app, accepted interface,
artwork, fonts, dependency versions and owner workspace are unchanged. The
[12 October report](UPSTREAM_NOTICE_REVIEW_20261012.md) remains historical.

## Verified sources

| Installed package | Source association | Original terms preserved |
| --- | --- | --- |
| fancy-canvas 2.1.0 | TradingView's official 2.1.0 tag resolves to commit 7ece7601f05b624496f485cee65789ad691427df. Author, package name, description, keywords, MIT designation and module exports match the published package. The source build rule takes the version from the release tag and includes only compiled files, explaining the omitted license. npm archive integrity was verified; no reproducible binary build is claimed. | Full MIT text and TradingView copyright |
| keyv 4.5.4 | Source manifest identifies 4.5.4 at commit 78b247b5b7a8c9b12154fbfae4295d6fb29158cf. Published index.js, index.d.ts and README.md match byte for byte. The preceding 4.5.4 commit has identical license terms. npm archive integrity was verified. | Full MIT text and Luke Childs/Jared Wray copyrights |
| random-user-agent 1.0.1 | Official PyPI source archive checksum verified. setup.py, README.md, all three package Python files and user_agents.zip match commit 9547a1d93558c5838f734357c695fee92be905f7 byte for byte. No independent signature verification is claimed. | Full MIT text and Luqman-Ud-Din Muhammad copyright |

The manifest records primary registry URLs, archive SHA-256 hashes and pinned
upstream file URLs/hashes. Original source bytes and line endings are retained.
Downloaded package/source files were inspected as data; none was executed.
The random-user-agent README credits a separate user-agent data source. Recovering
the software license does not settle that dataset's redistribution rights.

## Inventory results

| Local resolution | With preserved notices | Remaining package gaps | Original texts verified |
| --- | ---: | ---: | ---: |
| Installed frontend locations | 483 / 491 | 8 | 485 |
| Optional Python research distributions | 58 / 59 | 1 | 84 |

All preceding notice records/texts remain present. Total recovered locations are
55 frontend and four optional Python, backed by eight original upstream files.
The offline collector still checks exact versions, original hashes and contained
paths; existing installed notices take precedence. Platform-specific uninstalled
locations remain in the inventory. This is not a transitive Python lockfile or
complete redistribution clearance.

Remaining frontend gaps: @humanfs/types 0.15.0, @types/json5 0.0.29, client-only
0.0.1, dlv 1.1.3, language-subtag-registry 0.3.23, language-tags 1.0.9,
natural-compare 1.4.0 and stable-hash 0.0.5. The remaining optional Python gap
is sgmllib3k 1.0.0. License labels, sibling-package texts and README links were
not substituted for uncertain original notices. Maintainer review of bundled
vendor/data obligations and generated artwork remains required.

## Validation

Offline regeneration and all 485 frontend/84 Python original texts and hashes
have been verified, including retention of all preceding notices. All 21 existing
collector/package cases pass. The final ZIP is checked in an extracted copy for
manifest hashes, private-file exclusions, local links and identical source
reconstruction. All product/interface files are compared with the preceding
chart-setup archive; only the notice evidence and package allowlist change.
Pytest reports the existing async-configuration warning when plugins are
disabled for these synchronous package cases; it does not affect the 21 results.
No full product rebuild, new installation, real-provider acceptance or
independent-computer test is claimed for this notice-only change.

Review artifact: `gekko2-source-review-20261013-notice-supplement-final.zip`.
Source packages remain review-only. Earlier ZIPs are immutable; provider keys,
owner runtime data, downloaded source archives and raw screenshots stay excluded.
No publication, account activation, provider/model call or PC shutdown occurred.
Current release inputs remain in [release readiness](RELEASE_READINESS.md).
