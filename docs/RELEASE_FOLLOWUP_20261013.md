# Release follow-up - 13 October 2026

The accepted interface and paper implementation are unchanged. This follow-up
verifies the production preview after the [tooling correction](TOOLING_SECURITY_20261013.md),
preserves one additional original dependency notice and records the remaining
supported-linter migration blocker. The source package remains review-only.

## Browser verification

The contained, unpaired static export on loopback port 3006 was inspected on this
Windows computer. It used no provider keys, model calls, orders or owner database.

- Dark and light dashboards retain the detailed four animal portraits, black
  hole, sky and accepted composition. All five agent panels open in both themes
  with Manual, Python and AI choices.
- Light and system selections persist across reload. Ambient motion can be
  disabled and its state survives navigation and reload.
- Keyboard Enter selects an agent and opens its panel; Escape dismisses it.
- Dark and light mobile navigation reaches Strategies, Markets & charts, Journal and
  Connections. Their unpaired guidance is visible and there is no horizontal
  document overflow at the tested 390-pixel viewport.
- A genuine WebGL context-loss test changes the renderer from `three` to
  `fallback`, hides the canvas and retains all five agent controls. Reload
  restores the normal renderer. This is a local browser test, not another GPU
  or an independent-computer acceptance test.

Local desktop/mobile screenshots and check records are retained separately under
`dist/release-followup-20261013`; raw captures are excluded from the source ZIP.
The preceding checkpoint's CSS parity, production build and 434 backend results
remain their own evidence. This follow-up does not claim a new full backend run,
real data/chart acceptance, or measured frame-rate performance.

This follow-up reruns all 68 existing frontend tests, scoped lint, TypeScript and
22 collector/package cases successfully. The final ZIP is extracted and checked
for every manifest digest, private-file exclusions, unchanged product/style/art
bytes and identical reconstruction. One initial package probe ran before the new
report was saved and reported four missing-file failures; the completed source
passes all 22 cases. That staging log remains separate from final verification.

## Additional original notice

The installed natural-compare 1.4.0 archive omits its license. Its npm archive
integrity and published gitHead were verified. `index.js` matches the pinned
source byte for byte. Source metadata uses the sibling name natural-compare-lite;
the published metadata changes that name, and its README changes two external
links. Those differences are recorded rather than described as identical files.

The pinned upstream README preserves Lauri Rooden's dated copyright and points to
the author's license page. That original full MIT text was retrieved over HTTPS
and preserved unchanged alongside the pinned README. The current author-page
bytes are hash recorded; historical page bytes and signatures are not verified.
See the exact-version [source manifest](UPSTREAM_NOTICE_SOURCES.json).

The offline collector now preserves notices for **421 of 426 installed frontend
locations**. Five gaps remain: @humanfs/types 0.15.0, @types/json5 0.0.29,
client-only 0.0.1, language-subtag-registry 0.3.23 and language-tags 1.0.9.
Original package omissions remain distinguishable from reviewed supplements.
Optional Python notices are unchanged: 58 of 59, with sgmllib3k 1.0.0 unresolved.
Dataset/vendor/artwork rights and maintainer review are separate from notice
presence. No generic or sibling license is substituted for an uncertain source.

## Supported ESLint upgrade

The [official support table](https://eslint.org/version-support/) lists ESLint 9
as end of life and ESLint 10 as current. The published latest versions checked
today are ESLint 10.12.0, React plugin 7.37.5, Import plugin 2.32.0 and JSX
accessibility plugin 6.10.2. Those three plugins' declared peer ranges exclude
ESLint 10. The [React compatibility issue](https://github.com/jsx-eslint/eslint-plugin-react/issues/3977)
also records removed API failures. The parser, Hooks plugin and eslint-utils
declare compatible ranges, but that does not resolve the other three plugins.

The installed ESLint 9.39.5 and its actual support warning remain explicit. No
upgrade, peer-range override, compatibility shim or rule removal was applied.
Retain the 62 reviewed rules until compatible published plugins can pass clean
installation, exact policy parity, negative fixtures and the production checks.
The dated [compatibility record](ESLINT_COMPATIBILITY_20261013.json) preserves
checked versions, peer ranges and primary source links.

## Remaining release inputs

Real user-owned provider/model entitlement and revocation checks, another
computer's install/paper/recovery journey, remaining rights review, a private
security contact, GitHub destination and publication approval remain open.
See [release readiness](RELEASE_READINESS.md) and the
[completion checklist](COMPLETION_CHECKLIST.md). Gekko 1, private credentials and
owner runtime data are untouched. No publication or PC shutdown occurred.
