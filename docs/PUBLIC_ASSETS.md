# Artwork and third-party notices

The bundle contains Gekko 2 generated WebP assets created for the user's approved
cosmic concept using the built-in image generation tool. No third-party screenshot,
brand artwork, raw image or reference JPEG is distributed.

The 2026-10-05 orbital revision uses these four assets (1,415,990 bytes total):

| Asset under dashboard/public/art | Dimensions | Delivery bytes | Content |
| --- | --- | ---: | --- |
| orbital-constellations.webp | 1254 Ã— 1254 | 715,714 | True-alpha, equal-quadrant Hawk/Owl/Beaver/Octopus portrait atlas |
| orbital-sky-dark.webp | 1672 Ã— 941 | 179,724 | Continuous near-black, indigo and lavender astronomical sky |
| orbital-sky-light.webp | 1672 Ã— 941 | 246,802 | Continuous pearl and lavender companion sky |
| orbital-singularity.webp | 1448 Ã— 1086 | 273,750 | Transparent gold accretion disk and dark event horizon for static fallback |

Prompt briefs: create detailed luminous anatomical animal constellations with
transparent surrounding space; create matching quiet full-bleed dark and light
astronomical skies without animals, UI or a central object; create a transparent
inclined accretion disk with a lensed arc and opaque event horizon, without sky or
UI. The original generated PNGs were preserved locally. WebP copies were encoded
at quality 88 with alpha preserved; no visual retouching or added runtime dependency.

The three earlier astra-*.webp assets remain included because inherited shared
styles reference them. The current orbital scene uses the four assets above.

The maintainer authorized publication of this dashboard and its artwork. To the
extent the project holds rights in its generated images, those rights are
licensed under Apache 2.0 with the project. Reference screenshots and raw
generation files are excluded.
[OpenAI terms of use](https://openai.com/policies/row-terms-of-use/)

## Locally served fonts

Instrument Sans (regular/italic variable fonts) and Instrument Serif (regular/italic) are bundled unchanged from Google Fonts at the pinned commit recorded in `dashboard/public/fonts/SOURCE.json`. Each original binary has a SHA-256 digest and upstream URL. Original SIL Open Font License 1.1 copyright/license notices are shipped beside the font files. Fonts retain that license; the project's Apache license does not replace it. No font modification or renaming of the embedded font family was performed. The former Google Fonts CSS import was replaced with local font-face rules, so typography no longer requires an automatic Google request.

## Dependency notice inventory

Run `python tools/collect_dependency_notices.py` after a lockfile installation to
preserve installed top-level LICENSE, NOTICE, COPYING and COPYRIGHT texts. The
December clean-install inventory covers 345 installed dependency locations.
341 have preserved notices. The four omissions are recorded in the inventory.
Original package omissions remain distinguishable from installed notices. Two complete README files containing original
license text are included only for reviewed package/version pairs with exact
content hashes. DEPENDENCY_LICENSES.json lists each location, declared license,
installation state and notice hashes, including uninstalled platform packages.
The upstream supplement is offline, version specific and hash checked. Remaining
missing texts require upstream review; the additional natural-compare notice
and provenance are in [the follow-up](RELEASE_FOLLOWUP_20261013.md), and the exact
@types/json5 definition and license are in [the October review](FIRST_RUN_REVIEW_20261019.md).
Lightweight Charts retains its TradingView attribution in the chart interface
and THIRD_PARTY_NOTICES.txt. The December build removed the unused Firebase SDK.
Firebase Hosting serves static files. The source tree and ZIP exclude installed
dependencies, optional Python packages and their datasets. Three missing
original notices concern build tooling. The missing `client-only` original
concerns an empty browser export marker and a server-only error stub.
The licensed Next lint adaptation has its own original MIT notice and source
hashes under `dashboard/vendor/next-lint`; preserved Tailwind CSS retains the
complete original MIT text in `dashboard/app/globals.css`. The Apache project
license does not replace either upstream license.

With the optional research packages and the `packaging` development tool installed
(for example, `python -m pip install -e ".[test,research]"), run
`python tools/collect_dependency_notices.py --python-research` to also regenerate
PYTHON_RESEARCH_LICENSES.json and PYTHON_RESEARCH_NOTICES.txt. These describe the
local Python/platform resolution, not a transitive lockfile. They follow active
requirements and extras without importing providers or making network requests.
59 distributions are recorded; 58 now have original notice texts, including
three exact-version upstream OpenBB notices and random-user-agent 1.0.1. One
distribution still has no verified text: sgmllib3k 1.0.0. The user-agent dataset
credited by random-user-agent needs separate rights review. Missing installed
declared files remain explicit even when an upstream supplement is available.
Each original text retains its hash and decoding evidence. The project's Apache
license does not replace third-party terms. Detailed sources, remaining package
gaps and validation are in [notice recovery](UPSTREAM_NOTICE_REVIEW_20261013.md).

The current optional research pin includes patched python-dotenv 1.2.2; its
original notices replace version 1.0.1 in this inventory. A separate fresh
installation resolved 58 packages, with four missing notice texts. These are
different recorded resolutions, rather than a transitive lock or redistribution
clearance. Current security and fresh-install evidence is in
[the dependency checkpoint](DEPENDENCY_CHECK_20261009.md).
