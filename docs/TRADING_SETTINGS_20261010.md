# Saved trading preferences — 10 October 2026

Daily, Weekly and Monthly now control both the stored-history chart and deterministic research. The existing strategy library persists the selection alongside techniques, bounded parameters and indicator evidence. No new dependency, data stream, design theme or order permission was introduced.

Weekly and monthly bars use closed UTC calendar periods from saved daily inputs. Raw history is retained. Leading partial and current periods are excluded; OHLC and volume aggregate only supplied values. This does not certify exchange-calendar completeness. A conservative leading-period rule can omit a period whose first day was a holiday. Insufficient history remains explicit; the 400 daily-input limit and indicator defaults are unchanged.

The same selected bars feed techniques, all agent filters, indicators and bounded adaptation. Adaptation freezes the source run's calendar cutoff. Freshness and quote comparisons continue to use the latest raw daily input. Saving a timeframe invalidates older research, approvals, proposals and model context through the existing library version. Charts reject stale responses. Users still approve and separately confirm every local simulation.

## Verification

- All 391 supported backend tests pass across 34 files in the final isolated run, with provider traffic and active workspace ports blocked. No skips or test failures remain.
- All 47 frontend tests, TypeScript, lint and the production export pass. No frontend dependency or artwork changed.
- A separate fictional browser workspace verified keyboard saving, Weekly and Monthly chart/research parity, insufficient-history guidance, settings after page reload and server restart, and the light mobile form without horizontal overflow. The accepted dark appearance was restored.
- Review reproduced and fixed a UTC rollover leak in adaptation: it now compares only bars closed at the source research run timestamp. Boundary and warm-up regressions pass.
- Browser checks exposed stale export caching. Actual HTTP tests reproduced stale 304 responses for rebuilt HTML/JavaScript with the same timestamp; the local export server now returns fresh bytes and disables caching. Normal browser reload works after restart.
- No real provider request, paid development call or owner trading preference change was made. Browser candles and the $500 account were fictional and kept in a separate database.

Current source handoff: `gekko2-source-review-20261010-trading-settings-final.zip`, prepared locally through the existing allowlist. This is a source-review archive, not a publication or a fresh-machine acceptance result.

## Limits

- Supported path: local US stocks and ETFs, stored daily data, Daily/Weekly/Monthly analysis, separate manual approval and simulation.
- Intraday, other markets, live orders, custom executable strategy scripts and financial suitability advice remain unavailable.
- Indicator selection supplies evidence; it does not silently change technique entry rules. Default indicator parameters are fixed; supported technique parameters and agent numeric conditions can be changed explicitly.
- Previous release gates remain in [release readiness](RELEASE_READINESS.md). This feature does not resolve the development-only dependency advisory, another-machine smoke check or real user-owned provider acceptance.
