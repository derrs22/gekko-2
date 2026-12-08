# Volume and moving-average chart layers

12 October 2026. Local source-review checkpoint, not public-release approval.

## Behavior

Markets shows imported volume underneath the existing candles or close-only price
line. Selected SMA 20 and EMA 50 from Strategies appear as price overlays, with a
solid SMA and dashed EMA. The chart still uses Lightweight Charts 4.2.3 and its
existing creator attribution. No new dependency or provider fetch is introduced.

The bridge uses the existing research calculator on each completed-bar prefix,
then returns the values with the saved library version and timeframe. Cropping
to 21 or 63 bars retains those values and EMA seeding. Later prices cannot change
earlier points. Insufficient history returns an explicit warm-up reason with no
invented points; the accessible table labels unavailable values. Other selected
indicators remain research evidence rather than chart overlays.

Volume is shares and uses its own hidden scale in the lower chart area. Colors
compare close with open, or with the prior close for close-only records. A
recorded zero stays zero. The importer requires nonnegative volume; it does not
infer missing volume. Prices and indicators use the price scale above it.

## Verification

- 393 supported backend tests pass with disposable databases, sanitized environment,
  external/provider traffic and owner-port access blocked. Prefix/value parity,
  Daily/Weekly/Monthly, warm-up, permissions and read-only history are covered.
- 54 frontend tests pass, including range preservation, accessible values, theme
  updates, chart cleanup, cancelled loading and renderer-failure recovery.
- TypeScript, scoped lint and production export pass. The first export hit a
  sandbox permission error in a generated directory; rerunning outside that
  restriction completed successfully, without changing product source.
- The actual production export was served with a separate fictional workspace.
  Inspect dark/light desktop and 390-pixel mobile; verify volume, both averages,
  keyboard range selection, exact table, close-only/zero-volume inputs, motion-off,
  monthly warm-up and removing EMA through Strategies. No browser errors recorded.

These are local and mocked-data checks. They do not validate returns, real feeds,
another computer, chart trading or new order authority. The regular owner database
is not used for visual fixtures. Screenshot evidence is retained privately in the
checkout; it is excluded from the public source package.

Current scope is in [capabilities](CAPABILITIES.md), with remaining release inputs
in [the completion checklist](COMPLETION_CHECKLIST.md). Follow [local setup](QUICKSTART.md)
to enable the selected moving averages on your own imported history.
