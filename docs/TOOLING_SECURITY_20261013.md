# Tooling security correction - 13 October 2026

The complete and runtime npm audits both return exit 0 and **zero known vulnerabilities** on the corrected lockfile. This closes the previously recorded development-chain gate locally. It does not approve a public release or establish the absence of all vulnerabilities.

## Change and maintenance

The [braces advisory](https://github.com/advisories/GHSA-vfj7-8cjw-p6xm) still has no published patch in the checked version range. Instead of an audit exception or Next lint downgrade, the public workspace removes its two development paths into braces.

- Preserve the generated Tailwind 3.4.13 CSS, including its full original MIT text, in `dashboard/app/globals.css`. All 509 CSS nodes, declaration values and cascade order match the previous PostCSS result after normalizing line endings. Components, artwork and dark/light theme rules are unchanged. Native CSS and autoprefixer now handle styling; new Tailwind class names are not compiled. The unused Tailwind compiler/config are removed.
- Preserve all 22 original Next 16.3.8 rule implementations in [the licensed local adaptation](../dashboard/vendor/next-lint/README.md). Only the root-directory scanner replaces fast-glob with [Node 24 fs.globSync](https://nodejs.org/docs/latest-v24.x/api/fs.html#fsglobsyncpattern-options). Windows paths and directory filtering are tested; brace patterns and inputs longer than 1024 characters fail explicitly. Use an array of roots rather than brace alternatives. Recursive symlink traversal is outside this adaptation.
- Configure the same 62 active lint rules, severities and options directly with the exact reviewed parser/React/Hooks/Import/a11y versions. The relative-location check is retained. The vendored files are verified against the original npm archive integrity and carry original MIT attribution plus modification records. Package construction rejects unreviewed vendor changes.

This is a local maintained adaptation, not an upstream patch. A future Next update must review the matching upstream rules, update provenance/attribution and rerun policy/scanner/negative lint tests. Remove the adaptation when a compatible upstream dependency chain becomes available. Frontend development now requires Node.js 24 or newer; prepared CI already selects Node 24.

## Verification and limits

A fresh isolated public-registry lockfile installation, with lifecycle scripts disabled and empty npm user/global configuration, passes 68 frontend cases, scoped lint, TypeScript and the public production export. Negative fixtures still catch conditional hooks, invalid ARIA, internal anchors, relative location assignment and synchronous scripts. All 54 original plugin files match the reviewed archive; only the documented helper differs. All 434 supported backend/package cases also pass in the isolated copy using reused SDK-free test tools (one unused asyncio configuration warning with plugin autoload disabled). The contained export serves all 20 discovered local HTML/CSS/script/font/art resources and rejects project files. No provider, model or broker was contacted. No audit advisory is ignored.

The current notice inventory has 426 installed npm locations: 420 with preserved original texts and 6 remaining gaps. Optional Python evidence is unchanged. Notice presence is not redistribution clearance. Original Gekko 1, private keys and owner runtime data remain untouched.

Browser surfaces are unavailable in this session, so this is not a new rendered desktop/mobile acceptance claim. Exact CSS declaration/order parity and unchanged component/artwork bytes support preserving the previously accepted UI; a fresh browser smoke remains outstanding when a browser is connected.

[Current audit/status](DEPENDENCY_STATUS_20261013.json) records hashes, counts and scope. [Complete audit](DEPENDENCY_AUDIT.json) and [runtime audit](DEPENDENCY_RUNTIME_AUDIT_20261013.json) contain the raw npm results. The [11 October status](DEPENDENCY_STATUS_20261011.json) is immutable historical evidence; its then-published audit bytes are preserved in [the archived complete audit](DEPENDENCY_AUDIT_20261011.json), rather than being relabeled as current evidence.

Real user-owned provider checks, an independent computer's installation/paper journey, rights/security-contact review and publication approval remain separate release gates. See [the completion checklist](COMPLETION_CHECKLIST.md).
