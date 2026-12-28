# StudioGram 13.5 — source overlay and IPA workflow

Unofficial Telegram client based on the official Telegram-iOS source snapshot `4334a025cfdfcbf10ed5d98d5f07914797e7c19f` (app 13.5, Xcode 27.1). This is a build project, not a precompiled or signed IPA. It fetches the real Telegram source and its pinned Git submodules; the 182 MB GitHub source ZIP alone lacks submodule contents and cannot build directly.

## What you get

- The original Telegram messaging, authentication, groups and channels code from the pinned upstream repository.
- Settings → Profile Studio: a local profile/collectible editor which applies its saved appearance directly to My Profile on this device, with display name, sample username, sample number, emoji, badges, Premium preview, balances and rating, themes, and sample collectible cards. Save/reset locally per account. None of these displays changes real ownership, sends gifts, edits real account identity, or grants actual Premium.
- A native arm64 iPhoneOS IPA build job, using the official upstream Bazel wrapper. Original application extensions are excluded to reduce signing requirements. A private application-container/keychain fallback is provided when normal app groups are unavailable; the app's original account-lock/keychain protections are retained.
- No code from the analyzed LarpGram IPA, session exporter/importer, external registry, analytics or additional backend added by our customization. The base client still connects to Telegram and its upstream services; no independent upstream security audit is claimed.
- A separate name and primary icon. The base client retains upstream internal assets and references.

## 1. Create your GitHub repository (Windows is fine)

Create a new repository at https://github.com/new, e.g. `StudioGram`. Use a private repo for your own sideloading if preferred. Extract this archive locally. The `StudioGram` directory is the repository root; the hidden `.github` directory must be included. **Do not upload the 182 MB Telegram source ZIP.** The workflow gets the full source itself.

With Git for Windows installed, open Git Bash in the extracted folder and run:

```bash
git init -b main
git add .
git commit -m "Add StudioGram source and IPA workflow"
git remote add origin https://github.com/YOUR_USERNAME/StudioGram.git
git push -u origin main
```

If GitHub's browser uploader is easier, upload the extracted project files, including `.github/workflows/build-ipa.yml`, preserving their paths. Do not initialize a separate README on GitHub if using the Git commands above.

## 2. Configure genuine Telegram developer credentials

Get your own API ID and API hash at https://my.telegram.org/apps. In your GitHub repo select **Settings → Secrets and variables → Actions → New repository secret** and add:

| Secret | Value |
| --- | --- |
| `TELEGRAM_API_ID` | Numeric API ID from your Telegram application |
| `TELEGRAM_API_HASH` | 32-character API hash from your Telegram application |

Do not send either value to anyone or commit them to your repository. They are necessarily compiled into the client binary and should not be treated as a server-side secret. Never put your Telegram login code, session, Apple ID, Apple password or signing identity into this workflow.

Optional: set repository Actions **variable** `STUDIOGRAM_BUNDLE_ID` to your own distinct reverse-DNS bundle ID (default `org.studiogram.ios`). Keep the same ID when updating so the device keeps its own data. Do not use the official Telegram bundle ID.

## 3. Run the workflow

1. Open GitHub **Actions → Build StudioGram IPA → Run workflow**.
2. Select `xcode-27` (standard Apple Silicon runner). Xcode 27.1 is selected exactly to match the pinned official source. If that runner is no longer available or runs out of disk/RAM, a configured `xcode-27-xlarge` runner is available as an alternative and may incur charges.
3. A cold Bazel build is large and may take a long time. Check available Actions minutes and runner disk capacity. The job has a six-hour timeout.
4. On a successful run, open the run's **Artifacts** section and download `StudioGram-IPA`. Unzip that artifact. It contains `StudioGram.ipa` and its SHA-256 checksum.

The job generates temporary, publicly known upstream self-signed placeholder profiles **solely for the compile/package stage**. They are not Apple-trusted device provisioning profiles. The IPA must be re-signed by Sideloadly; it cannot be installed by trusting the CI placeholder. The workflow never needs your Apple ID.

## 4. Install via Sideloadly

1. Obtain Sideloadly from https://sideloadly.io/ and use its supported Windows Apple drivers/iTunes setup.
2. Connect your iPhone via USB, unlock it, and trust your computer if prompted.
3. Open Sideloadly, choose `StudioGram.ipa`, select the iPhone, and use your own Apple ID locally for legitimate signing. Leave the bundle ID stable across updates. No tweak injection is required.
4. Start signing. Follow Sideloadly's prompts; iOS may require Developer Mode and trusting the developer app. With a free Apple ID, expiration and signing limits apply. Renew through Sideloadly when needed.
5. Launch StudioGram; sign into an expendable test account first and test chats, passcode, display, and local preview save/reset. **Settings → Profile Studio** opens the local editor. Save your changes before closing the editor.

## Scope and known limitations

- Source anchors and local scripts were checked against the exact uploaded official source ZIP, and the placeholder profiles were generated and CMS-verified in a test. IPA validation tests use synthetic fixtures, not a real built app.
- The earlier revision built successfully. This profile integration revision has **not** been compiled using Xcode or installed/tested on an iPhone. Its first CI run is a real integration test. Do not treat this as guaranteed buildable or independently proven safe.
- The large upstream build may have runner storage, SDK, signing, or dependency issues; an upstream source change will make strict source anchors fail rather than silently patch the wrong code. The pinned checkout is intentional.
- No optional extensions (notification service/push delivery, widgets, share sheet, watch, broadcast extension) are included. Background delivery and paid Telegram services may be limited by side-loading and Apple's provisioning restrictions. Ordinary messaging is upstream, not independently verified here.
- The Profile Studio also changes the normal My Profile header and adds labeled sample collectible rows. Copy appearance as preview on another user’s profile imports the visible palette and loaded public collectible names/reference numbers; sample artwork is generic emoji, not the original NFT artwork. It deliberately does not overwrite your real Telegram account's profile, transaction history, or verified information.
- Keep signing identity, bundle ID and app-group configuration stable across reinstall/update; a different Apple signing identity changes keychain access. Do not migrate real accounts until tested.
- Review upstream licensing requirements at https://github.com/TelegramMessenger/Telegram-iOS before distributing binaries; preserve its source and license notices and provide corresponding source including this overlay. StudioGram is not affiliated with Telegram, Apple, or Sideloadly.

## Repository structure

- `.github/workflows/build-ipa.yml` — manually triggered build and artifact upload
- `scripts/apply_overlay.py` — exact, fail-closed modifications to the pinned source
- `scripts/configure_build.py` — build configuration and temporary non-device signing placeholders
- `scripts/verify_ipa.py` — validates arm64 device IPA structure and checksum
- `overlay/ProfileStudio.swift` — editable local-only SwiftUI profile studio
- `overlay/StudioProfileIntegration.swift` — read-only public palette and collectible reference import
- `overlay/StudioMark.svg` — original primary icon layer
- `tests/test_project.py` — local validation tests

Run local script tests with `python3 -m unittest discover -s tests -v`. For an automated, reproducible build, use the workflow above.
