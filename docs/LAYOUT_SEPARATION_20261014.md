# Strategies and chart layout correction

Strategies now starts with the existing Techniques/Indicators library and its
search, selection and customization controls. Its full orbital timeframe dial
and market-availability explorer remain in a native **Timeframe & market
availability** disclosure below the library, collapsed initially. The summary
shows the saved timeframe or preview state.

Markets & charts renders a distinct compact radio group with the same Daily,
Weekly and Monthly choices. It does not render the large orrery, introductory
readout or duplicated market explorer. The watchlist and price chart follow
the compact controls. Missing history remains an honest setup/empty state.

Both forms call the same save handler and existing versioned connection action.
Exploration remains an unsaved draft. Pairing, supported-timeframe, connection
error, pending-request and duplicate-save guards are retained. Saving changes
the shared chart/research setting and invalidates prior unfilled research
proposals. The backend, quote freshness and risk permissions are unchanged.

The controls reuse theme colors, existing instrument artwork and motion policy.
Native fieldset/legend/radios, focus-visible outlines, native disclosure behavior
and small-screen reflow preserve keyboard and touch access without WebGL.

Browser access was unavailable for this pass. No desktop/mobile screenshot or
visual inspection is claimed; those checks remain pending. Automated checks and
the public production export will be recorded after completion.

## Completed automated checks

- 72 frontend tests pass. The existing compact-form test now also verifies
  that the large dial, introduction and market explorer are absent.
- Scoped frontend lint passes with the existing accessibility/hooks policy.
- The isolated public-only production export compiles and validates TypeScript.
- 22 public-source packaging checks pass, including documentation links.
- Local public preview output was refreshed. Browser inventory returned no
  browser, so keyboard/touch behavior is covered by component checks and native
  controls, without claiming an actual browser or visual QA pass.

There are no backend, credential, provider-request, risk or execution changes.
Old source ZIPs are unchanged and are not snapshots of this correction.
