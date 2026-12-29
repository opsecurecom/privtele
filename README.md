# StudioGram — clean Telegram iOS appearance restart

This branch is a fresh, **source-level** customization of the official Telegram iOS 13.5 checkout, pinned at commit `4334a025cfdfcbf10ed5d98d5f07914797e7c19f`. It does not compile or copy the previous Profile Studio, artwork grid, custom username, or status implementation. All real Telegram settings, account data, messaging, purchases and subscription entitlement checks are retained.

## Profile customization

Open **Settings → Appearance → Profile customization**. Telegram's existing Profile and Name appearance controls are used without sample profile or chat cards in customization mode. Use Apply, then reopen My Profile.

- Select available profile colors, backgrounds and animated emoji statuses. The standard self-profile header consumes the saved appearance when rendering, without altering the real account model.
- Premium-style colors, animated statuses and backgrounds are cosmetic; Telegram's subscription badge continues to reflect the genuine subscription.
- Simulated Stars is a non-spendable local setting; it does not change the live wallet or purchasing screens.
- Browse native collectibles or load an exact Telegram collectible URL or slug. The native Gifts tab shows the resolved artwork with its real model, pattern, backdrop and animation. Imported items have no custom outlines or palette icons and are not included in real ownership counts, collection management or transfer actions. Tapping one opens the public gift details, including the actual owner.

**Scope:** the default (non-experimental) profile and settings header and the native Gifts pane have rendering integrations. The real username is unchanged. The experimental Profile v2 header, chat list/message name appearance, actual gift counts and Stars wallet are not changed. The single editor remains under Settings → Appearance. Artwork depends on publicly accessible Telegram API results. No special "local" text overlays, custom status text, duplicate artwork sections or fake account balances are rendered.

## Build

The last successful CircleCI configuration is preserved, including the pinned upstream, Xcode 27.1, arm64, m4pro.medium, isolated Git/LFS configuration, explicit `build_ipa` opt-in, TD prebuild and IPA verification. The existing `scripts/apply_overlay.py` filename is retained for workflow compatibility; it now patches official native source files, without importing any old overlay UI.

1. Set the normal `TELEGRAM_API_ID` and `TELEGRAM_API_HASH` environment variables in the CI project, not the repository.
2. Trigger the CircleCI pipeline on the branch containing this implementation with `build_ipa: true`, only if the free credit allowance permits.
3. After successful compilation and artifact verification, download `StudioGram.ipa` and re-sign it using Sideloadly.

The IPA structural check verifies iPhoneOS arm64, bundle identifier, display name, missing extensions, known unwanted session-export indicators, and generates a SHA256 checksum. It does not prove device behavior.

## Validation

Run `python3 -m unittest discover -s tests -v`. The source applicator rejects a different upstream version or altered patch anchors. On macOS, the source applicator also syntax-parses modified Swift sources before the expensive Bazel compile.

A Mac/Xcode build and an iPhone or recorded simulator inspection are still required to establish compilation, interactive functionality, and animation quality. Do not treat a successful source patch or an available settings interface as runtime verification.
