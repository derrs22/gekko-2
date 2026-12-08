# Exact-version upstream notice recovery - 12 October 2026

The installed packages omit some original license files. This pass preserves five
verbatim upstream texts and a version-specific [source manifest](UPSTREAM_NOTICE_SOURCES.json).
The offline collector uses these only when an installed exact package/version
has no local notice. Existing notices are retained; no license is replaced by
Gekko 2's Apache license. This is evidence preparation, not publication approval
or a declaration of complete redistribution compliance.

## Source verification

- npm package/version and published gitHead from the public registry link Firebase,
  UnRS and Undici records to exact repository commits. The Next family uses its
  exact v16.3.8 release tag; the downloaded source text is hash pinned locally.
- For OpenBB core 2.0.1, news 2.0.0 and Nasdaq 2.0.0, exact source archives matched
  PyPI's SHA-256. PyPI's provenance record and release page identify the publishing
  commits. No independent Sigstore signature/certificate validation is claimed.
- Full originals preserve Firebase's Apache/BSD content, upstream copyright holders
  and the complete license conditions. SPDX metadata and README links alone were
  not substituted for missing original texts.
- Every source file's original SHA-256 is checked on collection. Unsafe paths,
  symlinks, duplicate version records and modified texts stop regeneration.
  Version changes require a new reviewed record. The collector makes no network
  request and imports no research provider.

Primary OpenBB release evidence:
[core](https://pypi.org/project/openbb-core/2.0.1/),
[news](https://pypi.org/project/openbb-news/2.0.0/),
[Nasdaq](https://pypi.org/project/openbb-nasdaq/2.0.0/).
The manifest records all pinned upstream file URLs.

## Remaining review

Exact source text does not certify all embedded/bundled vendor obligations.
Uninstalled platform packages, remaining omitted notices and generated-artwork
redistribution still need maintainer review. Artwork provenance, unchanged local
font hashes and original font licenses remain in [public assets](PUBLIC_ASSETS.md).
No dependencies, accepted interface, provider accounts, original project,
runtime records or release permissions are changed.

## Results

- 491 installed frontend locations: 481 now have preserved notice text. The 53
  recovered locations supplement the earlier 428. All 483 original notice
  texts/hashes in the frontend output were verified, including multiple notices
  in some packages and the unchanged versioned TradingView creator attribution.
- 59 locally resolved optional research distributions: 57 have notices. The
  three recovered OpenBB notices reduce the five earlier gaps to two. All 83
  Python notice texts/hashes were verified, preserving source decoding and line endings.
- 21 focused collector/package cases passed: exact versions, installed-text
  precedence, missing installed files, modified bytes, duplicate versions,
  path/symlink containment and inclusion of every source file in the archive.
- Product, interface, artwork, fonts, dependency pins and prepared CI retain
  the preceding verified handoff bytes. No production rebuild or full backend
  rerun is claimed for this notice-only change.

Remaining installed frontend notice gaps: @humanfs/types 0.15.0, @types/json5
0.0.29, client-only 0.0.1, dlv 1.1.3, fancy-canvas 2.1.0, keyv 4.5.4,
language-subtag-registry 0.3.23, language-tags 1.0.9, natural-compare 1.4.0 and
stable-hash 0.0.5. Optional Python gaps: random-user-agent 1.0.1 and sgmllib3k
1.0.0. Their package omissions and source uncertainty stay explicit; full terms
were not fabricated from a license label. 60 uninstalled platform locations are
also retained in the frontend inventory for platform-specific review.

Review artifact: `gekko2-source-review-20261012-notices-final.zip`, with checksum
and isolated package evidence beside it in the local dist folder. Earlier ZIPs
stay immutable. No account activation, owner settings change, publication or
shutdown occurred. Final browser acceptance is still pending because no browser
surface is connected. All other public release inputs remain in
[release readiness](RELEASE_READINESS.md).
