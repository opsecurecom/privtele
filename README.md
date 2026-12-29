# StudioGram — clean Telegram iOS appearance restart

This branch is a fresh, **source-level** customization of the official Telegram iOS 13.5 checkout, pinned at commit `4334a025cfdfcbf10ed5d98d5f07914797e7c19f`. It does not compile or copy the previous Profile Studio, artwork grid, custom username, or status implementation. All real Telegram settings, account data, messaging, purchases and subscription entitlement checks are retained.

## Preview controls

Open **Settings → Appearance → Profile customization preview**. This opens Telegram's own appearance controller in a separate, local-only mode.

- Use the existing native Profile and Name appearance controls to select available colors and background emoji.
- The Emoji status preview uses the existing Telegram emoji selector and animated renderer.
- The Premium appearance preview uses the existing Premium badge renderer; it does not subscribe the account or grant paid functionality.
- Simulated Stars uses a labeled, non-spendable local amount. It is not written into the real Stars wallet.
- Browse the native collectible picker, or enter an exact Telegram collectible URL (e.g. `https://t.me/nft/Name-123`) or slug. The app requests the actual collectible and renders its real model, backdrop and pattern via the original GiftItemComponent. No Unicode emoji substitutes or fabricated gift records.
- Save preview stores the selection on the device, scoped to the current account and peer. Reopen this panel to see the saved draft.

**Current scope:** the appearance draft renders in the two native appearance preview screens and their native collectible picker. It is not injected into the live profile, chat list, gift inventory, purchase screens, or wallet. Publicly available collectibles and emoji are subject to Telegram's actual API availability. The selected collectible can decorate the native profile preview as supported by Telegram; this does not add it to the account's Gifts tab. The real username is untouched. No new customization entry is added outside Settings → Appearance.

## Build

The last successful CircleCI configuration is preserved, including the pinned upstream, Xcode 27.1, arm64, m4pro.medium, isolated Git/LFS configuration, explicit `build_ipa` opt-in, TD prebuild and IPA verification. The existing `scripts/apply_overlay.py` filename is retained for workflow compatibility; it now patches official native source files, without importing any old overlay UI.

1. Set the normal `TELEGRAM_API_ID` and `TELEGRAM_API_HASH` environment variables in the CI project, not the repository.
2. Trigger the CircleCI pipeline on the branch containing this implementation with `build_ipa: true`, only if the free credit allowance permits.
3. After successful compilation and artifact verification, download `StudioGram.ipa` and re-sign it using Sideloadly.

The IPA structural check verifies iPhoneOS arm64, bundle identifier, display name, missing extensions, known unwanted session-export indicators, and generates a SHA256 checksum. It does not prove device behavior.

## Validation

Run `python3 -m unittest discover -s tests -v`. The source applicator rejects a different upstream version or altered patch anchors. On macOS, the source applicator also syntax-parses modified Swift sources before the expensive Bazel compile.

A Mac/Xcode build and an iPhone or recorded simulator inspection are still required to establish compilation, interactive functionality, and animation quality. Do not treat a successful source patch or an available settings interface as runtime verification.
