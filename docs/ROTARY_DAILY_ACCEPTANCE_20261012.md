# Rotary controls and daily updates — 12 October 2026

The final rendered acceptance gate is complete on this Windows computer. This
is local verification with fictional data, not real-account or public-release
approval. It supersedes the pending browser checks in the earlier
[daily-sync](DAILY_HISTORY_SYNC_20261012.md) and instrument reports.

## Verified in the browser

| Check | Result |
| --- | --- |
| Central timeframe dial | Click, Left/Right and Home/End select supported Daily, Weekly and Monthly choices; direct native radios also work. Minute/Hourly explain unavailable inputs without changing the selected timeframe. |
| Saving and chart parity | Paired changes remain Draft until Save timeframe succeeds. Weekly saved in Markets appears in Strategies; Monthly saved in Strategies appears in Markets and its chart. The fixture was returned to saved Daily. |
| Aggregation and indicators | The 200 daily-input fixture produces eight completed Monthly bars. Missing SMA 20 / EMA 50 warm-up is reported; no Daily fallback or invented bars are used. |
| Daily prerequisites | Enable is disabled without an eligible Alpaca-history symbol, including when only a manual CSV exists. One explicit mocked AAPL fetch makes the symbol eligible. |
| Daily enable and status | Checkbox plus Save starts the automatic worker. One automatic mocked check returns unchanged and shows its last successful timestamp. History/research versions are preserved. |
| Stop after connection removal | After removing the fixture's fake history credentials, Stop daily updates still succeeds by keyboard. The saved state is off, enabling is disabled and the earlier result remains visible. |
| Responsive appearance | Dark/light desktop, 390px light mobile and 320px dark mobile controls inspected. Final dark mobile keyboard focus is clear of the fixed navigation. |
| Persistence and cleanup | Reload retains dark/motion-off appearance and saved Daily/off fixture state. Reload requires pairing again. The fictional browser pairing was cleared and fixture bridge stopped. |

The fixture used a new temporary database, a $500 fictional paper profile, a
200-bar manual MSFT CSV and guarded mocked Alpaca transport. Its final assertions
record **two mock requests, zero external-provider requests**, unchanged manual
CSV, disabled daily sync, and no proposals, AI requests or research runs. No
owner key, private runtime log or owner database was accessed. No owner daily
sync, broker connection or account setting was activated.

## Small accessibility correction

The root document inherited smooth scrolling even with ambient motion off. Two
CSS rules now disable that scrolling when motion is off and reserve bottom
scroll space for mobile navigation. At 390 × 844, the focused Save button ended
at y=400 while navigation began at y=773; computed scrolling was `auto` with
86px bottom scroll padding. The accepted artwork, composition, components,
dependencies and trading behavior are unchanged.

## Validation and evidence

- All **62 frontend tests**, TypeScript, scoped ESLint and production export pass
  in the current checkout. The export required the normal approved Windows
  build permissions after a sandbox directory-creation failure.
- All **21 focused notice/package cases** pass in an extracted source copy.
  Archive manifest, private/runtime exclusions, shipped local Markdown links
  and byte-identical source reconstruction are checked. This pass does not
  claim a fresh dependency installation or another full backend suite.
- The earlier extracted **414-case backend** and fresh offline frontend evidence
  remains the [source handoff checkpoint](SOURCE_HANDOFF_20261012.md). Backend,
  dependency and workflow bytes are preserved in this pass.
- Private browser evidence is retained in `dist/rotary-daily-ui-20261012`:
  `markets-light-desktop.jpg`, `markets-light-mobile-draft.jpg`,
  `markets-dark-mobile-320.jpg`, `markets-dark-desktop-final.jpg`,
  `daily-enabled-light.jpg`, `daily-enabled-light-mobile.jpg`,
  `daily-stopped-dark-desktop.jpg`, `daily-stopped-dark-mobile.jpg`, and
  `fixture-result.json`. Raw screenshots, fixture access keys and runtime
  databases are excluded from the review archive.

This targeted follow-up does not repeat every five-agent dialog, reduced-motion
or WebGL fallback case; those remain the earlier accepted interface evidence.
Real user-owned accounts, another computer, the unresolved development advisory,
notice/artwork review and publication inputs stay open in
[release readiness](RELEASE_READINESS.md).

Source review: `gekko2-source-review-20261012-ui-acceptance-final.zip`. Previous
archives remain immutable. The loopback preview stays available, the normal
viewport is restored, dark/motion-off preferences are retained, and the PC stays
on. No deployment or GitHub publication occurred.
