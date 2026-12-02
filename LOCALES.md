# OmegaShell locales — 2026-12-02

Primary frontend: https://chain.omegadn.ir
API: https://rpcnode.omegadn.ir
Existing GitHub Pages CNAME is not changed by this release.

All five entry pages use shared/omega-locale.js, with localStorage key
omega.locale.v1; supported languages fa (default), en and ar. The preference
is origin-scoped. The chat UI follows the page locale; chat content does not
get automatically translated.

Root, Pi and Psi use separate presentation catalogs. Pi preserves raw RPC
payloads, numeric values and identifiers. Phi uses a presentation-string
catalog and targeted changes to the pinned compiled accounting application
from SoheilNikzad/soheil/accounting. The original uncompiled Phi source was
not available. Tau uses the existing WeSee translation system plus a catalog
for hard-coded presentation labels, including listing and tokenization forms.
The two pinned bundles were modified in place; entry asset cache versions
were incremented. Original account names, transaction descriptions, asset
records and underlying form values remain unchanged. Some legacy dynamic
messages, mock-data descriptions and labels derived from stored data can
still appear in their original language. These are not new translated data.

The WeSee source import workflow replaces the Tau build, so any future
upstream import must reapply locale integration, additional catalog and
responsive layout, then rerun the tests. Do not silently overwrite the
localized bundle. Prefer porting the changes to the original source before
the next upstream rebuild. The import workflow was not triggered or changed.

Tests: node scripts/test-shell-locales.mjs, node scripts/test-psi-locale.mjs,
node scripts/test-chat.mjs (CHROME_PATH points to an installed Chrome).
Browser tests cover default, switching, persistence, native Tau language
picker, responsive 390/1366 px, Phi navigation, Pi mocked RPC response,
Psi form state and shared chat behavior. Psi additionally tested at 320 px.
No live financial transactions, registration or chat requests were sent.
No exhaustive administrative/wizard end-to-end coverage or financial
correctness certification is claimed.
