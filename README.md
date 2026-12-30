# StudioGram — clean Telegram iOS appearance restart

This branch is a fresh, **source-level** customization of the official Telegram iOS 13.5 checkout, pinned at commit `4334a025cfdfcbf10ed5d98d5f07914797e7c19f`. It does not compile or copy the previous Profile Studio, artwork grid, custom username, or status implementation. All real Telegram settings, account data, messaging, purchases and subscription entitlement checks are retained.

## Profile customization

Open **Settings → Appearance → Profile customization**. Telegram's existing Profile and Name appearance controls are used without sample profile or chat cards in customization mode. Use Apply, then reopen My Profile or other cached screens (relaunch if needed).

- Select available profile colors, backgrounds and animated emoji statuses. The standard self-profile header consumes the saved appearance when rendering, without altering the real account model.
- Premium-style colors, animated statuses and backgrounds are cosmetic. The native Premium badge can also be demonstrated on the marked My Profile screen. Everywhere else the genuine subscription and paid feature gates are unchanged.
- Simulated Stars is a non-spendable local setting. The existing native Stars balance number and its collapsed header show the configured simulated amount, with the original caption changed to identify it as non-spendable. No supplementary balance row is added to Gifts. The actual account balance, TON wallet, gift purchase balances and purchasing actions remain unchanged.
- Browse native collectibles or load an exact Telegram collectible URL or slug. The native Gifts tab shows the resolved artwork with its real model, pattern, backdrop and animation. Imported items have no custom outlines or palette icons and are not included in real ownership counts, collection management or transfer actions. Tapping one opens the public gift details, including the actual owner.

- Enter `@username` or `https://t.me/username` in the same collectible import field, and use Load collectible or appearance. This reads another accessible user's public appearance, all API-visible displayed collectible pages, and all active public usernames (including collectible aliases). Imported artwork is merged with existing custom artwork. The editor imports the public display name and active aliases into the draft and keeps the reference list. Display-only name, username and sample phone fields can also be configured manually. My Profile renders those values in the existing native header and info rows with one small “Demo profile” label on the existing status line rather than in the name; sample identity rows do not perform real account actions. Tapping the displayed main username or any additional username opens its public Fragment page in both native profile layouts. The marked modern My Profile header displays the imported user’s publicly accessible avatar using Telegram’s native avatar component. The account’s real photo and profile-editing actions remain unchanged. The importer does not copy private photos, phone numbers, private gifts, ownership, verification markers, ratings or account rights. Wait for the import to finish before applying. Telegram does not expose every private or hidden gift or username to other accounts.

**Scope:** native profile headers (both implementations), Settings, the native Gifts pane, both chat-list headers, native peer-list status decorations and selected message author/reply/forward appearance paths use the shared self-account rendering projection. The original username, actual Premium badge and phone remain genuine everywhere outside the marked My Profile screen. Real account editing, gift ownership counts and the live Stars wallet remain genuine. Cached screens may require reopening. This is not a guarantee of every surface or device behavior: native compilation and iPhone testing are still outstanding. The single editor remains under Settings → Appearance. Artwork depends on publicly accessible Telegram API results. Only the marked My Profile status line has the Demo indicator. No extra profile banners or duplicate artwork sections are rendered; the simulated amount is explicitly identified in the existing Stars balance display. The borrowed avatar is read-only and its availability depends on Telegram’s public profile access.

## Build

The last successful CircleCI configuration is preserved, including the pinned upstream, Xcode 27.1, arm64, m4pro.medium, isolated Git/LFS configuration, explicit `build_ipa` opt-in, TD prebuild and IPA verification. The existing `scripts/apply_overlay.py` filename is retained for workflow compatibility; it now patches official native source files, without importing any old overlay UI.

1. Set the normal `TELEGRAM_API_ID` and `TELEGRAM_API_HASH` environment variables in the CI project, not the repository.
2. Trigger the CircleCI pipeline on the branch containing this implementation with `build_ipa: true`, only if the free credit allowance permits.
3. After successful compilation and artifact verification, download `StudioGram.ipa` and re-sign it using Sideloadly.

The IPA structural check verifies iPhoneOS arm64, bundle identifier, display name, missing extensions, known unwanted session-export indicators, and generates a SHA256 checksum. It does not prove device behavior.

## Validation

Run `python3 -m unittest discover -s tests -v`. The source applicator rejects a different upstream version or altered patch anchors. On macOS, the source applicator also syntax-parses modified Swift sources before the expensive Bazel compile.

A Mac/Xcode build and an iPhone or recorded simulator inspection are still required to establish compilation, interactive functionality, and animation quality. Do not treat a successful source patch or an available settings interface as runtime verification.
