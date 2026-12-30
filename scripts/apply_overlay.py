#!/usr/bin/env python3
"""Apply clean native Telegram preview changes to the pinned official source.

The legacy filename is retained solely so the known-good CI workflow stays unchanged.
No previous UI overlay is copied or used.
"""
from pathlib import Path
import argparse, json, re, sys, subprocess

def replace(root, relative, old, new):
    path = root / relative
    data = path.read_text(encoding="utf-8")
    if data.count(old) != 1:
        raise RuntimeError(f"{relative}: expected one exact upstream anchor, got {data.count(old)}")
    path.write_text(data.replace(old, new, 1), encoding="utf-8")

def apply_build_compatibility(root):
    replace(root, 'Telegram/BUILD', '    <key>CFBundleDisplayName</key>\n    <string>Telegram</string>\n    <key>CFBundleIdentifier</key>\n    <string>{telegram_bundle_id}</string>', '    <key>CFBundleDisplayName</key>\n    <string>StudioGram</string>\n    <key>CFBundleIdentifier</key>\n    <string>{telegram_bundle_id}</string>')
    for path in (root/'Telegram/Telegram-iOS').glob('*.lproj/InfoPlist.strings'):
        data = path.read_text(encoding='utf-8')
        updated = re.sub(r'"CFBundleDisplayName"\s*=\s*"[^"]*";', '"CFBundleDisplayName" = "StudioGram";', data)
        if data != updated: path.write_text(updated, encoding='utf-8')
    passcode = 'submodules/PasscodeCore/Sources/Passcode.swift'
    replace(root, passcode, '    public let keychainScope: String?\n\n    public init(appGroupIdentifier: String, processRole: ProcessRole, biometricKeychainService: String? = nil, keychainScope: String? = nil) {','    public let keychainScope: String?\n    public let usePrivateStorage: Bool\n\n    public init(appGroupIdentifier: String, processRole: ProcessRole, biometricKeychainService: String? = nil, keychainScope: String? = nil, usePrivateStorage: Bool = false) {')
    replace(root, passcode, '        self.keychainScope = keychainScope\n', '        self.keychainScope = keychainScope\n        self.usePrivateStorage = usePrivateStorage\n')
    replace(root, passcode, '    public func sharedAccessGroup() throws -> String {\n        self.mutex.lock()\n        defer { self.mutex.unlock() }\n        guard let configuration = self.configuration else { throw PasscodeError.unavailable }\n        return configuration.appGroupIdentifier\n    }', '    public func sharedAccessGroup() throws -> String {\n        self.mutex.lock()\n        guard let configuration = self.configuration else {\n            self.mutex.unlock()\n            throw PasscodeError.unavailable\n        }\n        self.mutex.unlock()\n        if configuration.processRole == .mainApp && configuration.usePrivateStorage {\n            return try self.privateAccessGroup()\n        }\n        return configuration.appGroupIdentifier\n    }')
    app = 'submodules/TelegramUI/Sources/AppDelegate.swift'
    replace(root, app, '        try! PasscodeEnvironment.shared.configure(PasscodeConfiguration(appGroupIdentifier: appGroupName, processRole: .mainApp, biometricKeychainService: walletBiometricKeychainService), privateAccessGroup: {\n            BuildConfig.keychainAccessGroup(baseAppBundleId: baseAppBundleId)\n        })\n        let maybeAppGroupUrl = FileManager.default.containerURL(forSecurityApplicationGroupIdentifier: appGroupName)', '        let sharedContainer = FileManager.default.containerURL(forSecurityApplicationGroupIdentifier: appGroupName)\n        let maybeAppGroupUrl = sharedContainer ?? (try? FileManager.default.url(for: .applicationSupportDirectory, in: .userDomainMask, appropriateFor: nil, create: true))\n        try! PasscodeEnvironment.shared.configure(PasscodeConfiguration(appGroupIdentifier: appGroupName, processRole: .mainApp, biometricKeychainService: walletBiometricKeychainService, usePrivateStorage: sharedContainer == nil), privateAccessGroup: {\n            BuildConfig.keychainAccessGroup(baseAppBundleId: baseAppBundleId)\n        })')
    replace(root, 'build-system/Make/Make.py', '        if self.disable_provisioning_profiles:\n            combined_arguments += [\'--//Telegram:disableProvisioningProfiles\']', '        if self.disable_provisioning_profiles:\n            combined_arguments += [\'--//Telegram:disableProvisioningProfiles\']\n        if os.getenv("STUDIOGRAM_SIDELOAD_BUILD") == "1":\n            combined_arguments += ["--//Telegram:disableExtensions"]')


APPEARANCE = 'submodules/TelegramUI/Components/Settings/PeerNameColorScreen/'
USER = APPEARANCE + 'Sources/UserApperanceScreen.swift'
PROFILE = APPEARANCE + 'Sources/PeerNameColorProfilePreviewItem.swift'
GIFTS = APPEARANCE + 'Sources/GiftListItemComponent.swift'
SETTINGS = 'submodules/SettingsUI/Sources/Themes/ThemeSettingsController.swift'
EMOJI_PICKER = 'submodules/TelegramUI/Components/EmojiStatusSelectionComponent/Sources/EmojiStatusSelectionComponent.swift'

LOCAL_MODEL = '''
/// A device-local appearance draft. Never pass this state to TelegramEngine,
/// Postbox account data, a purchase controller, or a peer's real entitlements.
private struct LocalAppearancePreview: Codable, Equatable {
    var nameColorPreset: Int32?
    var nameCollectible: PeerCollectibleColor?
    var profileColor: Int32?
    var nameBackground: Int64?
    var profileBackground: Int64?
    var status: PeerEmojiStatus?
    var premium: Bool
    var simulatedStars: Int64
    var giftSlugs: [String]
    var importedSourceUsername: String?
    var importedPublicUsernames: [String]?
    var importedCollectibleUsernames: [String]?
    var demoDisplayName: String?
    var demoPhone: String?
    var demoUsername: String?

    private static func key(_ context: AccountContext) -> String {
        return "studiogram.native-preview.v2." + String(context.account.id.int64) + "." + String(context.account.peerId.id._internalGetInt64Value())
    }

    static func load(_ context: AccountContext) -> LocalAppearancePreview? {
        guard let data = UserDefaults.standard.data(forKey: key(context)) else {
            return nil
        }
        return try? JSONDecoder().decode(Self.self, from: data)
    }

    func save(_ context: AccountContext) throws {
        UserDefaults.standard.set(try JSONEncoder().encode(self), forKey: Self.key(context))
    }
}
'''

def apply_native_appearance(root):
    def edit(old, new):
        replace(root, USER, old, new)

    edit('import GiftViewScreen\n', 'import GiftViewScreen\nimport ListTextFieldItemComponent\n')
    replace(root, APPEARANCE + 'BUILD',
            '        "//submodules/TelegramUI/Components/ListActionItemComponent",\n',
            '        "//submodules/TelegramUI/Components/ListActionItemComponent",\n        "//submodules/TelegramUI/Components/ListTextFieldItemComponent",\n')
    edit('final class UserAppearanceScreenComponent: Component {', LOCAL_MODEL + '\nfinal class UserAppearanceScreenComponent: Component {')
    edit('    let context: AccountContext\n\n    init(\n        context: AccountContext\n    ) {\n        self.context = context\n    }',
         '''    let context: AccountContext
    let localPreview: Bool

    init(
        context: AccountContext,
        localPreview: Bool = false
    ) {
        self.context = context
        self.localPreview = localPreview
    }''')
    edit('        return true\n    }\n    \n    private final class ContentsData',
         '        return lhs.context === rhs.context && lhs.localPreview == rhs.localPreview\n    }\n    \n    private final class ContentsData')
    edit('        private var cachedIconFiles: [Int64: TelegramMediaFile] = [:]\n',
         '''        private var cachedIconFiles: [Int64: TelegramMediaFile] = [:]
        private var localPreviewLoaded = false
        private var initialLocalPreview: LocalAppearancePreview?
        private var previewStarsText = ""
        private var previewGiftInput = ""
        private var previewGiftSlugs: [String] = []
        private var previewGifts: [StarGift.UniqueGift] = []
        private var importedSourceUsername: String?
        private var importedPublicUsernames: [String] = []
        private var importedCollectibleUsernames: [String] = []
        private var demoNameText = ""
        private var demoPhoneText = ""
        private var demoUsernameText = ""
        private var demoNameReset: ListTextFieldItemComponent.ResetText?
        private var demoUsernameReset: ListTextFieldItemComponent.ResetText?
        private var demoPremiumAppearance = false
        private let localReads = DisposableSet()
        private let localGiftLookup = MetaDisposable()
        private var publicImportPending = false
''')
    edit('            self.contentsDataDisposable?.dispose()\n',
         '            self.localReads.dispose()\n            self.localGiftLookup.dispose()\n            self.contentsDataDisposable?.dispose()\n')
    edit('            if !resolvedState.changes.isEmpty {\n                let presentationData',
         '            if component.localPreview ? self.localDraft(resolvedState) != self.initialLocalPreview : !resolvedState.changes.isEmpty {\n                let presentationData')
    edit('        private func applySettings() {', '''        private func localDraft(_ resolvedState: ResolvedState) -> LocalAppearancePreview {
            let preset: Int32?
            let collectible: PeerCollectibleColor?
            switch resolvedState.nameColor {
            case let .preset(color):
                preset = color.rawValue
                collectible = nil
            case let .collectible(color):
                preset = nil
                collectible = color
            }
            return LocalAppearancePreview(
                nameColorPreset: preset,
                nameCollectible: collectible,
                profileColor: resolvedState.profileColor?.rawValue,
                nameBackground: resolvedState.replyFileId,
                profileBackground: resolvedState.backgroundFileId,
                status: resolvedState.emojiStatus,
                premium: self.demoPremiumAppearance,
                simulatedStars: Int64(self.previewStarsText) ?? 0,
                giftSlugs: self.previewGiftSlugs,
                importedSourceUsername: self.importedSourceUsername,
                importedPublicUsernames: self.importedSourceUsername == nil ? nil : self.importedPublicUsernames,
                importedCollectibleUsernames: self.importedSourceUsername == nil ? nil : self.importedCollectibleUsernames,
                demoDisplayName: self.demoNameText.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty ? nil : self.demoNameText.trimmingCharacters(in: .whitespacesAndNewlines),
                demoPhone: self.demoPhoneText.isEmpty ? nil : self.demoPhoneText,
                demoUsername: self.demoUsernameText
            )
        }

        private func loadLocalDraft(context: AccountContext) {
            guard !self.localPreviewLoaded, self.contentsData?.peer != nil else {
                return
            }
            self.localPreviewLoaded = true
            if let stored = LocalAppearancePreview.load(context) {
                if let collectible = stored.nameCollectible {
                    self.updatedPeerNameColor = .collectible(collectible)
                } else if let value = stored.nameColorPreset {
                    self.updatedPeerNameColor = .preset(PeerNameColor(rawValue: value))
                }
                self.updatedPeerProfileColor = .some(stored.profileColor.map { PeerNameColor(rawValue: $0) })
                self.updatedPeerNameEmoji = .some(stored.nameBackground)
                self.updatedPeerProfileEmoji = .some(stored.profileBackground)
                self.updatedPeerStatus = .some(stored.status)
                self.previewStarsText = String(stored.simulatedStars)
                self.previewGiftSlugs = stored.giftSlugs
                self.importedSourceUsername = stored.importedSourceUsername
                self.importedPublicUsernames = stored.importedPublicUsernames ?? []
                self.importedCollectibleUsernames = stored.importedCollectibleUsernames ?? []
                self.demoNameText = stored.demoDisplayName ?? ""
                self.demoPhoneText = stored.demoPhone ?? ""
                self.demoUsernameText = stored.demoUsername ?? stored.importedPublicUsernames?.first ?? ""
                self.demoPremiumAppearance = stored.premium

                var ids = [stored.nameBackground, stored.profileBackground, stored.status?.fileId].compactMap { $0 }
                if let status = stored.status, case let .starGift(_, _, _, _, pattern, _, _, _, _) = status.content {
                    ids.append(pattern)
                }
                if !ids.isEmpty {
                    self.localReads.add((context.engine.stickers.resolveInlineStickers(fileIds: Array(Set(ids)))
                    |> deliverOnMainQueue).start(next: { [weak self] files in
                        guard let self else { return }
                        self.cachedIconFiles.merge(files, uniquingKeysWith: { _, new in new })
                        if !self.isUpdating { self.state?.updated() }
                    }))
                }
                for slug in stored.giftSlugs {
                    self.localReads.add((context.engine.payments.getUniqueStarGift(slug: slug)
                    |> deliverOnMainQueue).start(next: { [weak self] gift in
                        guard let self else { return }
                        guard self.previewGiftSlugs.contains(where: { $0.caseInsensitiveCompare(slug) == .orderedSame }) else { return }
                        self.rememberPreviewGift(gift)
                    }, error: { _ in }))
                }
            }
            if let resolved = self.resolveState() {
                self.initialLocalPreview = self.localDraft(resolved)
            }
        }

        private func rememberPreviewGift(_ gift: StarGift.UniqueGift) {
            if !self.previewGifts.contains(where: { $0.id == gift.id }) {
                self.previewGifts.append(gift)
            }
            if !self.previewGiftSlugs.contains(where: { $0.caseInsensitiveCompare(gift.slug) == .orderedSame }) {
                self.previewGiftSlugs.append(gift.slug)
            }
            for attribute in gift.attributes {
                switch attribute {
                case let .model(_, file, _, _), let .pattern(_, file, _):
                    self.cachedIconFiles[file.fileId.id] = file
                default:
                    break
                }
            }
            if !self.isUpdating {
                self.state?.updated(transition: .immediate)
            }
        }

        private func localGiftError(_ text: String) {
            guard let component = self.component, let environment = self.environment else { return }
            environment.controller()?.present(textAlertController(
                context: component.context, title: nil, text: text,
                actions: [TextAlertAction(type: .defaultAction, title: environment.strings.Common_OK, action: {})]
            ), in: .window(.root))
        }

        private func importPreviewGift() {
            guard let component = self.component, component.localPreview else { return }
            self.endEditing(true)
            let raw = self.previewGiftInput.trimmingCharacters(in: .whitespacesAndNewlines)
            // Reuse the existing import field and keyboard Go action.
            if raw.hasPrefix("@") || (raw.hasPrefix("https://t.me/") && !raw.hasPrefix("https://t.me/nft/")) {
                self.importPublicAppearance(raw, context: component.context)
                return
            }
            let slug = raw.hasPrefix("https://t.me/nft/") ? String(raw.dropFirst("https://t.me/nft/".count)) : raw
            guard slug.range(of: "^[A-Za-z0-9]+-[0-9]+$", options: .regularExpression) != nil else {
                self.localGiftError("Enter a collectible link, slug, or @username.")
                return
            }
            self.publicImportPending = false
            self.localGiftLookup.set((component.context.engine.payments.getUniqueStarGift(slug: slug)
            |> deliverOnMainQueue).start(next: { [weak self] gift in
                self?.rememberPreviewGift(gift)
            }, error: { [weak self] _ in
                self?.localGiftError("Telegram could not load this collectible. Check its link and try again.")
            }))
        }

        private func importPublicAppearance(_ input: String, context: AccountContext) {
            let username = (input.hasPrefix("@") ? String(input.dropFirst()) : String(input.dropFirst("https://t.me/".count))).lowercased()
            guard username.range(of: "^[A-Za-z0-9_]{3,32}$", options: .regularExpression) != nil else {
                self.localGiftError("Enter a valid Telegram username.")
                return
            }

            // Resolve the public handle first, bypassing older cached misses.
            // If that fails, use the same search APIs as Telegram's peer search.
            // Never import a fuzzy match or an inactive collectible username.
            let matchesUsername: (EnginePeer) -> Bool = { peer in
                guard case .user = peer, peer.id != context.account.peerId else { return false }
                if peer.addressName?.lowercased() == username { return true }
                return peer.usernames.contains(where: {
                    $0.flags.contains(.isActive) && $0.username.lowercased() == username
                })
            }
            let lookup = context.engine.peers.resolvePeerByName(name: username, referrer: nil, ageLimit: 0)
            |> filter { result in
                if case .result = result { return true }
                return false
            }
            |> mapToSignal { result -> Signal<EnginePeer?, NoError> in
                if case let .result(peer) = result, let peer, matchesUsername(peer) {
                    return .single(peer)
                }
                return context.engine.contacts.searchLocalPeers(query: username, scope: .privateChats)
                |> take(1)
                |> mapToSignal { peers -> Signal<EnginePeer?, NoError> in
                    if let exact = peers.compactMap({ $0.peer }).first(where: matchesUsername) {
                        return .single(exact)
                    }
                    return context.engine.contacts.searchRemotePeers(query: username, scope: .privateChats)
                    |> map { local, remote in
                        return (local + remote).map { $0.peer }.first(where: matchesUsername)
                    }
                }
            }
            |> take(1)
            |> mapToSignal { peer -> Signal<EnginePeer?, NoError> in
                guard let peer, let reference = PeerReference(peer._asPeer()) else { return .single(peer) }
                return context.engine.peers.updatedRemotePeer(peer: reference)
                |> map { refreshed -> EnginePeer? in
                    return matchesUsername(refreshed) ? refreshed : peer
                }
                |> `catch` { _ in .single(peer) }
            }
            |> take(1)
            self.publicImportPending = true
            let reads = DisposableSet()
            self.localGiftLookup.set(reads)
            reads.add((lookup |> deliverOnMainQueue).start(next: { [weak self, weak reads] peer in
                guard let self, let reads else { return }
                guard let peer else {
                    self.publicImportPending = false
                    self.localGiftError("Telegram could not find this exact username. Open its profile in Telegram and try again.")
                    return
                }
                // Collect public reference data for the visibly marked own-profile demo.
                // Never assign these to the genuine signed-in peer.
                var seenUsernames = Set<String>()
                var publicUsernames: [String] = []
                if let primary = peer.addressName, !primary.isEmpty,
                    seenUsernames.insert(primary.lowercased()).inserted {
                    publicUsernames.append(primary)
                }
                let activeAliases = peer.usernames.filter { $0.flags.contains(.isActive) }
                for alias in activeAliases {
                    if seenUsernames.insert(alias.username.lowercased()).inserted {
                        publicUsernames.append(alias.username)
                    }
                }
                self.importedSourceUsername = username
                self.importedPublicUsernames = publicUsernames
                self.importedCollectibleUsernames = activeAliases.filter {
                    !$0.flags.contains(.isEditable)
                }.map { $0.username }

                self.demoNameText = peer.compactDisplayTitle
                self.demoNameReset = ListTextFieldItemComponent.ResetText(value: self.demoNameText)
                self.demoUsernameText = publicUsernames.first ?? ""
                self.demoUsernameReset = ListTextFieldItemComponent.ResetText(value: self.demoUsernameText)
                self.demoPremiumAppearance = peer.isPremium
                // Do not copy private phone numbers, avatars, messages or account rights into the signed-in account. The public reference avatar is rendered only on the marked My Profile screen.
                // Imported name and aliases are display-only on the marked My Profile screen.
                self.selectedNameGift = nil
                self.selectedProfileGift = nil
                self.updatedPeerNameColor = peer.nameColor ?? .preset(.blue)
                self.updatedPeerProfileColor = .some(peer.profileColor)
                self.updatedPeerNameEmoji = .some(peer.backgroundEmojiId)
                self.updatedPeerProfileEmoji = .some(peer.profileBackgroundEmojiId)
                self.updatedPeerStatus = .some(peer.emojiStatus)
                var ids = [peer.backgroundEmojiId, peer.profileBackgroundEmojiId, peer.emojiStatus?.fileId].compactMap { $0 }
                if let status = peer.emojiStatus, case let .starGift(_, _, _, _, pattern, _, _, _, _) = status.content {
                    ids.append(pattern)
                }
                if !ids.isEmpty {
                    reads.add((context.engine.stickers.resolveInlineStickers(fileIds: Array(Set(ids)))
                    |> deliverOnMainQueue).start(next: { [weak self] files in
                        guard let self else { return }
                        self.cachedIconFiles.merge(files, uniquingKeysWith: { _, new in new })
                        if !self.isUpdating { self.state?.updated(transition: .immediate) }
                    }))
                }
                // Use Telegram's public gift inventory query in read-only mode.
                // Only displayed collectibles become artwork; references and
                // genuine ownership are never imported into the signed-in account.
                let gifts = ProfileGiftsContext(account: context.account, peerId: peer.id, limit: 36)
                var offsets = Set<String>()
                var importedGifts: [StarGift.UniqueGift] = []
                var didFinish = false
                reads.add((gifts.state |> deliverOnMainQueue).start(next: { [weak self, weak reads, gifts] state in
                    guard let self, reads != nil, !didFinish else { return }
                    // Native public list: wait for a ready page, then retain only
                    // public displayed unique gifts. Never finalize an initial placeholder.
                    guard state.count != nil, case let .ready(canLoadMore, nextOffset) = state.dataState else { return }
                    if canLoadMore && nextOffset == nil { return }
                    for entry in state.gifts where entry.savedToProfile {
                        if case let .unique(gift) = entry.gift, !importedGifts.contains(where: { $0.id == gift.id }) {
                            importedGifts.append(gift)
                        }
                    }
                    if canLoadMore, let nextOffset, offsets.insert(nextOffset).inserted {
                        gifts.loadMore()
                    } else {
                        // Merge decorative collectibles without deleting the user's
                        // manually added artwork or changing the native collection.
                        didFinish = true
                        self.publicImportPending = false
                        var existingIds = Set(self.previewGifts.map { $0.id })
                        var existingSlugs = Set(self.previewGiftSlugs.map { $0.lowercased() })
                        for gift in importedGifts {
                            if existingIds.insert(gift.id).inserted {
                                self.previewGifts.append(gift)
                            }
                            if existingSlugs.insert(gift.slug.lowercased()).inserted {
                                self.previewGiftSlugs.append(gift.slug)
                            }
                            for attribute in gift.attributes {
                                switch attribute {
                                case let .model(_, file, _, _), let .pattern(_, file, _):
                                    self.cachedIconFiles[file.fileId.id] = file
                                default:
                                    break
                                }
                            }
                        }
                        if !self.isUpdating { self.state?.updated(transition: .immediate) }
                    }
                }))
                if !self.isUpdating { self.state?.updated(transition: .immediate) }
            }))
        }

        private func localControls(component: UserAppearanceScreenComponent, environment: EnvironmentType, resolved: ResolvedState) -> [AnyComponentWithIdentity<Empty>] {
            let theme = environment.theme
            func title(_ text: String) -> AnyComponent<Empty> {
                return AnyComponent(MultilineTextComponent(text: .plain(NSAttributedString(string: text, font: Font.regular(17.0), textColor: theme.list.itemPrimaryTextColor))))
            }
            var items: [AnyComponentWithIdentity<Empty>] = [
                AnyComponentWithIdentity(id: "demoName", component: AnyComponent(ListTextFieldItemComponent(
                    style: .glass, theme: theme, initialText: self.demoNameText, resetText: self.demoNameReset,
                    placeholder: "Display name", characterLimit: 64, hasClearButton: true,
                    autocapitalizationType: .words, autocorrectionType: .no, returnKeyType: .done,
                    updated: { [weak self] text in self?.demoNameText = text },
                    onReturn: { [weak self] in self?.endEditing(true) }
                ))),
                AnyComponentWithIdentity(id: "demoUsername", component: AnyComponent(ListTextFieldItemComponent(
                    style: .glass, theme: theme, initialText: self.demoUsernameText, resetText: self.demoUsernameReset,
                    placeholder: "Username", characterLimit: 32, hasClearButton: true,
                    autocapitalizationType: .none, autocorrectionType: .no, returnKeyType: .done,
                    updated: { [weak self] text in self?.demoUsernameText = text },
                    shouldUpdateText: { text in text.isEmpty || text.range(of: "^[A-Za-z0-9_]{1,32}$", options: .regularExpression) != nil },
                    onReturn: { [weak self] in self?.endEditing(true) }
                ))),
                AnyComponentWithIdentity(id: "demoPhone", component: AnyComponent(ListTextFieldItemComponent(
                    style: .glass, theme: theme, initialText: self.demoPhoneText,
                    placeholder: "Sample phone number", characterLimit: 24, hasClearButton: true,
                    autocapitalizationType: .none, autocorrectionType: .no, returnKeyType: .done,
                    updated: { [weak self] text in self?.demoPhoneText = text },
                    shouldUpdateText: { text in text.isEmpty || text.range(of: "^[+]?[0-9 ()-]*$", options: .regularExpression) != nil },
                    onReturn: { [weak self] in self?.endEditing(true) }
                ))),
                AnyComponentWithIdentity(id: "demoPremium", component: AnyComponent(ListActionItemComponent(
                    theme: theme, style: .glass, title: title(self.demoPremiumAppearance ? "Premium appearance: On" : "Premium appearance: Off"),
                    action: { [weak self] _ in
                        guard let self else { return }
                        self.demoPremiumAppearance.toggle()
                        self.state?.updated(transition: .immediate)
                    }
                ))),
                AnyComponentWithIdentity(id: "localStatus", component: AnyComponent(ListActionItemComponent(
                    theme: theme, style: .glass, title: title("Emoji status preview"),
                    icon: ListActionItemComponent.Icon(component: AnyComponentWithIdentity(id: 0, component: AnyComponent(EmojiActionIconComponent(
                        context: component.context, color: theme.list.itemAccentColor,
                        fileId: resolved.emojiStatus?.fileId,
                        file: resolved.emojiStatus.flatMap { self.cachedIconFiles[$0.fileId] }
                    )))),
                    action: { [weak self] view in
                        guard let self, let iconView = (view as? ListActionItemComponent.View)?.iconView else { return }
                        self.openEmojiSetup(sourceView: iconView, currentFileId: resolved.emojiStatus?.fileId, color: theme.list.itemAccentColor, subject: .status)
                    }
                ))),
                AnyComponentWithIdentity(id: "localStarsTitle", component: AnyComponent(ListActionItemComponent(
                    theme: theme, style: .glass, title: title("Simulated Stars balance"),
                    icon: ListActionItemComponent.Icon(component: AnyComponentWithIdentity(
                        id: 0, component: AnyComponent(BundleIconComponent(name: "Chat/Message/StarsCount", tintColor: theme.list.itemAccentColor))
                    )),
                    accessory: nil, action: nil
                ))),
                AnyComponentWithIdentity(id: "localStars", component: AnyComponent(ListTextFieldItemComponent(
                    style: .glass, theme: theme, initialText: self.previewStarsText,
                    placeholder: "0", characterLimit: 19, hasClearButton: true,
                    autocapitalizationType: .none, autocorrectionType: .no, returnKeyType: .done,
                    updated: { [weak self] text in self?.previewStarsText = text },
                    shouldUpdateText: { text in
                        return text.isEmpty || (text.utf8.allSatisfy { $0 >= 48 && $0 <= 57 } && Int64(text) != nil)
                    },
                    onReturn: { [weak self] in self?.endEditing(true) }
                ))),
                AnyComponentWithIdentity(id: "localCollectible", component: AnyComponent(ListTextFieldItemComponent(
                    style: .glass, theme: theme, initialText: self.previewGiftInput,
                    placeholder: "Collectible link or @username", characterLimit: 160,
                    autocapitalizationType: .none, autocorrectionType: .no, returnKeyType: .go,
                    updated: { [weak self] text in self?.previewGiftInput = text },
                    onReturn: { [weak self] in self?.importPreviewGift() }
                ))),
                AnyComponentWithIdentity(id: "localLoadGift", component: AnyComponent(ListActionItemComponent(
                    theme: theme, style: .glass, title: title("Load collectible or appearance"),
                    action: { [weak self] _ in self?.importPreviewGift() }
                )))
            ]
            if let source = self.importedSourceUsername, !self.importedPublicUsernames.isEmpty {
                // One native list row, only within the existing editor after import.
                // Tap to copy every known public alias as text; no live profile spoofing.
                let collectibleAliases = Set(self.importedCollectibleUsernames.map { $0.lowercased() })
                let aliases = self.importedPublicUsernames.map { "@" + $0 }
                let displayAliases = self.importedPublicUsernames.map {
                    "@" + $0 + (collectibleAliases.contains($0.lowercased()) ? " (collectible)" : "")
                }
                let display = "Imported from @" + source + ":\\n" + displayAliases.joined(separator: "\\n")
                items.append(AnyComponentWithIdentity(id: "importedPublicUsernames", component: AnyComponent(ListActionItemComponent(
                    theme: theme, style: .glass, title: AnyComponent(MultilineTextComponent(
                        text: .plain(NSAttributedString(string: display, font: Font.regular(15.0), textColor: theme.list.itemPrimaryTextColor)),
                        maximumNumberOfLines: 0
                    )),
                    action: { _ in
                        UIPasteboard.general.string = aliases.joined(separator: "\\n")
                    }
                ))))
            }
            return items
        }

        private func applySettings() {''')
    edit('''            if self.isApplyingSettings {
                return
            }
            if resolvedState.changes.isEmpty {''',
         '''            if self.isApplyingSettings {
                return
            }
            // This branch ends here, before any real entitlement, purchase, or account update.
            if component.localPreview {
                guard !self.publicImportPending else {
                    self.localGiftError("Wait for the profile appearance to finish loading.")
                    return
                }
                do {
                    try self.localDraft(resolvedState).save(component.context)
                    environment.controller()?.dismiss()
                } catch {
                    self.localGiftError("Could not save the local preview.")
                }
                return
            }
            if resolvedState.changes.isEmpty {''')
    edit('''                    self.contentsData = contentsData
                    ''',
         '''                    self.contentsData = contentsData
                    if component.localPreview {
                        self.loadLocalDraft(context: component.context)
                    }
                    ''')
    edit('''            self.emojiStatusSelectionController = controller
            environment.controller()?.present(controller, in: .window(.root))''',
         '''            controller.localAppearancePreview = component.localPreview
            self.emojiStatusSelectionController = controller
            environment.controller()?.present(controller, in: .window(.root))''')
    edit('''                let previewFooterRawText = environment.strings.ProfileColorSetup_ProfileColorPreviewInfo.replacingOccurrences''',
         '''                let previewFooterRawText = environment.strings.ProfileColorSetup_ProfileColorPreviewInfo.replacingOccurrences''')
    # The source has a matching name-color section as well. Limit this change to
    # the native profile section, leaving the name section unchanged.
    path = root / USER
    data = path.read_text()
    old = """                                tag: addIconsTag
                            )))
                        ],
                        displaySeparators: true,
                        extendsItemHighlightToSection: false"""
    new = """                                tag: addIconsTag
                            )))
                        ] + (component.localPreview ? self.localControls(component: component, environment: environment, resolved: resolvedState) : []),
                        displaySeparators: true,
                        extendsItemHighlightToSection: false"""
    assert data.count(old) == 2, 'upstream color sections changed'
    path.write_text(data.replace(old, new, 1))
    edit('''                                    gifts: contentsData.gifts,
                                    starGifts: contentsData.starGifts,''',
         '''                                    gifts: component.localPreview ? contentsData.gifts + self.previewGifts.filter { gift in !contentsData.gifts.contains(where: { $0.id == gift.id }) } : contentsData.gifts,
                                    starGifts: contentsData.starGifts,
                                    localPreview: component.localPreview,''')
    edit('''                                    gifts: self.starGifts,
                                    starGifts: peerColorStarGifts,''',
         '''                                    gifts: component.localPreview ? self.starGifts + self.previewGifts.filter { gift in gift.peerColor != nil && !self.starGifts.contains(where: { $0.id == gift.id }) } : self.starGifts,
                                    starGifts: peerColorStarGifts,
                                    localPreview: component.localPreview,''')
    # Both original sections use the same heading; replace each exact occurrence.
    path = root / USER
    data = path.read_text()
    old = 'string: environment.strings.NameColor_GiftTitle.uppercased(),'
    assert data.count(old) == 2, 'upstream gift headers changed'
    path.write_text(data.replace(old, 'string: component.localPreview ? "Collectible previews" : environment.strings.NameColor_GiftTitle.uppercased(),'))
    edit('''            var buttonTitle = environment.strings.ProfileColorSetup_ApplyStyle''',
         '''            var buttonTitle = component.localPreview ? "Save preview" : environment.strings.ProfileColorSetup_ApplyStyle''')
    edit('''            if let gift = selectedGift, let resellAmounts = gift.resellAmounts, let starsAmount = resellAmounts.first(where: { $0.currency == .stars }) {''',
         '''            if !component.localPreview, let gift = selectedGift, let resellAmounts = gift.resellAmounts, let starsAmount = resellAmounts.first(where: { $0.currency == .stars }) {''')
    edit('''                self.commitBuy()
                return
            }
            \n            self.isApplyingSettings = true''',
         '''                self.commitBuy()
                return
            }
            \n            self.isApplyingSettings = true''') # assert original branch remains
    # Guard the purchase entry as defense in depth, including indirect callbacks.
    edit('''        private func commitBuy(acceptedPrice: CurrencyAmount? = nil, skipConfirmation: Bool = false) {''',
         '''        private func commitBuy(acceptedPrice: CurrencyAmount? = nil, skipConfirmation: Bool = false) {
            guard self.component?.localPreview != true else { return }''')
    edit('''    private let context: AccountContext
    fileprivate let focusOnItemTag''',
         '''    private let context: AccountContext
    private let localPreview: Bool
    fileprivate let focusOnItemTag''')
    edit('''        focusOnItemTag: UserAppearanceEntryTag? = nil
    ) {
        self.context = context''',
         '''        focusOnItemTag: UserAppearanceEntryTag? = nil,
        localPreview: Bool = false
    ) {
        self.context = context
        self.localPreview = localPreview''')
    edit('''                presentationData.strings.ProfileColorSetup_TitleProfile,
                presentationData.strings.ProfileColorSetup_TitleName''',
         '''                localPreview ? "Profile preview" : presentationData.strings.ProfileColorSetup_TitleProfile,
                localPreview ? "Name preview" : presentationData.strings.ProfileColorSetup_TitleName''')
    edit('''        super.init(context: context, component: UserAppearanceScreenComponent(
            context: context
        )''',
         '''        super.init(context: context, component: UserAppearanceScreenComponent(
            context: context, localPreview: localPreview
        )''')
    edit('''            strings.ProfileColorSetup_TitleProfile,
            strings.ProfileColorSetup_TitleName''',
         '''            self.localPreview ? "Profile preview" : strings.ProfileColorSetup_TitleProfile,
            self.localPreview ? "Name preview" : strings.ProfileColorSetup_TitleName''')

    # The name screen's original text describes genuine account appearance.
    edit('string: environment.strings.NameColor_ChatPreview_Description_Account,',
         'string: component.localPreview ? "Local name and message appearance preview." : environment.strings.NameColor_ChatPreview_Description_Account,')

    # Preserve all original picker modes; prevent the real status mutation path
    # from being reachable through a long press inside the local-only picker.
    replace(root, EMOJI_PICKER, '    public var pushController: ((ViewController) -> Void)?\n',
            '    public var pushController: ((ViewController) -> Void)?\n    public var localAppearancePreview: Bool = false\n')
    replace(root, EMOJI_PICKER, '            if isPreview {\n                guard let item = item else {',
            '            if isPreview && controller.localAppearancePreview {\n                return\n            }\n            if isPreview {\n                guard let item = item else {')

    # Picker search can display publicly available Premium emoji artwork in this
    # local renderer without changing the actual premium flag or installing packs.
    replace(root, EMOJI_PICKER,
            '                    addGroupAction: { groupId, isPremiumLocked, _ in\n',
            '                    addGroupAction: { groupId, isPremiumLocked, _ in\n                        guard self?.controller?.localAppearancePreview != true else { return }\n')
    replace(root, EMOJI_PICKER,
            '                                let hasPremium = context.engine.data.subscribe(',
            '                                let localAppearancePreview = self.controller?.localAppearancePreview == true\n                                let hasPremium = context.engine.data.subscribe(')
    replace(root, EMOJI_PICKER,
            '                                            if itemFile.isPremiumEmoji && !hasPremium {',
            '                                            if itemFile.isPremiumEmoji && !hasPremium && !localAppearancePreview {')

def apply_native_gift_picker(root):
    def edit(old, new):
        replace(root, GIFTS, old, new)

    edit('    let selectedId: Int64?\n', '    let selectedId: Int64?\n    let localPreview: Bool\n')
    edit('        starGifts: [StarGift],\n        selectedId:', '        starGifts: [StarGift],\n        localPreview: Bool = false,\n        selectedId:')
    edit('        self.starGifts = starGifts\n', '        self.starGifts = starGifts\n        self.localPreview = localPreview\n')
    edit('        if lhs.selectedId != rhs.selectedId {', '        if lhs.selectedId != rhs.selectedId || lhs.localPreview != rhs.localPreview {')
    edit('title: component.strings.ProfileColorSetup_MyGifts', 'title: component.localPreview ? "Preview gifts" : component.strings.ProfileColorSetup_MyGifts')
    edit('''                switch component.subject {
                case .profile:
                    emptyText = component.strings.ProfileColorSetup_NoProfileGiftsPlaceholder
                case .name:
                    emptyText = component.strings.ProfileColorSetup_NoNameGiftsPlaceholder
                }''',
         '''                if component.localPreview {
                    emptyText = "Choose a collectible to preview."
                } else {
                    switch component.subject {
                    case .profile:
                        emptyText = component.strings.ProfileColorSetup_NoProfileGiftsPlaceholder
                    case .name:
                        emptyText = component.strings.ProfileColorSetup_NoNameGiftsPlaceholder
                    }
                }''')
    edit('string: component.strings.ProfileColorSetup_BrowseGiftsForPurchase,',
         'string: component.localPreview ? "Browse collectibles" : component.strings.ProfileColorSetup_BrowseGiftsForPurchase,')
    edit('''price: self.selectedGiftId != 0 ?''', '''price: self.selectedGiftId != 0 && !component.localPreview ?''')

def apply_settings_entry(root):
    def edit(old, new):
        replace(root, SETTINGS, old, new)

    # Keep Telegram's genuine Your Color entry and all genuine account editing.
    # This is the sole additional customization entry, under Settings > Appearance.
    edit('    case nameColor(PresentationTheme, String, String, PeerNameColors.Colors?, PeerNameColors.Colors?)\n',
         '    case nameColor(PresentationTheme, String, String, PeerNameColors.Colors?, PeerNameColors.Colors?)\n    case localProfilePreview(PresentationTheme)\n')
    edit('case .themeListHeader, .chatPreview, .themes, .chatTheme, .wallpaper, .nameColor:',
         'case .themeListHeader, .chatPreview, .themes, .chatTheme, .wallpaper, .nameColor, .localProfilePreview:')
    edit('''        case .nameColor:
            return 5
        case .bubbleMode:''',
         '''        case .nameColor:
            return 5
        case .localProfilePreview:
            return 6
        case .bubbleMode:''')
    # Move the subsequent stable IDs by one (no duplicate IDs).
    path = root / SETTINGS
    data = path.read_text()
    start = data.index('        case .bubbleMode:\n            return 6')
    end = data.index('    static func ==(lhs: ThemeSettingsControllerEntry', start)
    data = data[:start] + re.sub(r'return (\d+)', lambda match: 'return ' + str(int(match.group(1)) + 1), data[start:end]) + data[end:]
    path.write_text(data)
    edit('''            case let .bubbleMode(lhsTheme, lhsText, lhsValue):''',
         '''            case let .localProfilePreview(lhsTheme):
                if case let .localProfilePreview(rhsTheme) = rhs {
                    return lhsTheme === rhsTheme
                }
                return false
            case let .bubbleMode(lhsTheme, lhsText, lhsValue):''')
    edit('''            case let .bubbleMode(_, title, value):''',
         '''            case .localProfilePreview:
                return ItemListDisclosureItem(presentationData: presentationData, systemStyle: .glass, title: "Profile customization preview", label: "", sectionId: self.section, style: .blocks, action: {
                    arguments.openLocalProfilePreview()
                })
            case let .bubbleMode(_, title, value):''')
    edit('    let openNameColorSettings: () -> Void\n',
         '    let openNameColorSettings: () -> Void\n    let openLocalProfilePreview: () -> Void\n')
    edit('        openNameColorSettings: @escaping () -> Void,\n',
         '        openNameColorSettings: @escaping () -> Void,\n        openLocalProfilePreview: @escaping () -> Void,\n')
    edit('        self.openNameColorSettings = openNameColorSettings\n',
         '        self.openNameColorSettings = openNameColorSettings\n        self.openLocalProfilePreview = openLocalProfilePreview\n')
    edit('''        pushControllerImpl?(UserAppearanceScreen(context: context))
    },''',
         '''        pushControllerImpl?(UserAppearanceScreen(context: context))
    }, openLocalProfilePreview: {
        pushControllerImpl?(UserAppearanceScreen(context: context, localPreview: true))
    },''')
    edit('''    entries.append(.nameColor(presentationData.theme, presentationData.strings.Settings_YourColor, accountPeer?.compactDisplayTitle ?? "", colors, profileColors))''',
         '''    entries.append(.nameColor(presentationData.theme, presentationData.strings.Settings_YourColor, accountPeer?.compactDisplayTitle ?? "", colors, profileColors))
    entries.append(.localProfilePreview(presentationData.theme))''')

# Native live rendering integration. Only the current account's own profile can
# read the local draft; no Postbox account data, gift inventory or entitlement is modified.
ACCOUNT_LOCAL = 'submodules/AccountContext/Sources/LocalAppearancePreview.swift'
HEADER = 'submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/PeerInfoHeaderNode.swift'
SCREEN = 'submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/PeerInfoScreen.swift'
DATA = 'submodules/TelegramUI/Components/PeerInfo/PeerInfoData/Sources/PeerInfoData.swift'
GRID = 'submodules/TelegramUI/Components/PeerInfo/PeerInfoVisualMediaPaneNode/Sources/GiftsListView.swift'

def apply_live_profile(root):
    # Move the draft to the shared AccountContext module, without moving any real
    # peer or inventory data. Keep the existing per-account persistence key.
    editor = root / USER
    editor_text = editor.read_text()
    assert editor_text.count(LOCAL_MODEL) == 1
    editor.write_text(editor_text.replace(LOCAL_MODEL, '', 1))
    model = LOCAL_MODEL.replace('private struct LocalAppearancePreview', 'public struct LocalAppearancePreview')
    model = re.sub(r'^    var (\w+:)', r'    public var \1', model, flags=re.M)
    model = model.replace('    static func load', '    public static func load').replace('    func save', '    public func save')
    model = model.replace('    private static func key', '''    public init(nameColorPreset: Int32?, nameCollectible: PeerCollectibleColor?, profileColor: Int32?, nameBackground: Int64?, profileBackground: Int64?, status: PeerEmojiStatus?, premium: Bool, simulatedStars: Int64, giftSlugs: [String], importedSourceUsername: String? = nil, importedPublicUsernames: [String]? = nil, importedCollectibleUsernames: [String]? = nil, demoDisplayName: String? = nil, demoPhone: String? = nil, demoUsername: String? = nil) {
        self.nameColorPreset = nameColorPreset
        self.nameCollectible = nameCollectible
        self.profileColor = profileColor
        self.nameBackground = nameBackground
        self.profileBackground = profileBackground
        self.status = status
        self.premium = premium
        self.simulatedStars = simulatedStars
        self.giftSlugs = giftSlugs
        self.importedSourceUsername = importedSourceUsername
        self.importedPublicUsernames = importedPublicUsernames
        self.importedCollectibleUsernames = importedCollectibleUsernames
        self.demoDisplayName = demoDisplayName
        self.demoPhone = demoPhone
        self.demoUsername = demoUsername
    }

    /// The public alias list is confined to the marked self-profile display.
    public var demoAliases: [String] {
        guard let main = self.demoUsername ?? self.importedPublicUsernames?.first, !main.isEmpty else { return [] }
        var seen = Set<String>()
        return ([main] + (self.importedPublicUsernames ?? [])).filter {
            !$0.isEmpty && seen.insert($0.lowercased()).inserted
        }
    }

    /// A public Fragment page, never an account action or ownership lookup for the current peer.
    public static func fragmentUsernameURL(_ value: String) -> String? {
        let alias = value.hasPrefix("@") ? String(value.dropFirst()) : value
        guard alias.range(of: "^[A-Za-z0-9_]{3,32}$", options: .regularExpression) != nil else { return nil }
        return "https://fragment.com/username/" + alias
    }

    /// Presentation-only value. Never assign this to an account, peer store, or request.
    private func displayPeer(_ peer: EnginePeer) -> EnginePeer {
        guard case let .user(user) = peer else { return peer }
        var result = user.withUpdatedProfileColor(self.profileColor.map { PeerNameColor(rawValue: $0) })
            .withUpdatedProfileBackgroundEmojiId(self.profileBackground)
            .withUpdatedBackgroundEmojiId(self.nameBackground)
            .withUpdatedEmojiStatus(self.status)
        if let collectible = self.nameCollectible {
            result = result.withUpdatedNameColor(.collectible(collectible))
        } else if let preset = self.nameColorPreset {
            result = result.withUpdatedNameColor(.preset(PeerNameColor(rawValue: preset)))
        }
        return .user(result)
    }

    /// Only UI rendering may consume this projection. Account identity, flags,
    /// messages, verification and transaction models always use the real peer.
    public static func renderedPeer(_ context: AccountContext, peer: EnginePeer?) -> EnginePeer? {
        guard let peer, peer.id == context.account.peerId, let draft = load(context) else {
            return peer
        }
        return draft.displayPeer(peer)
    }

    private static let appearanceDidChange = Notification.Name("StudioGramAppearanceDidChange")

    public static func updates(_ context: AccountContext) -> Signal<Void, NoError> {
        let accountKey = key(context)
        return Signal { subscriber in
            let observer = NotificationCenter.default.addObserver(forName: Self.appearanceDidChange, object: nil, queue: nil) { notification in
                if notification.object as? String == accountKey {
                    subscriber.putNext(())
                }
            }
            subscriber.putNext(())
            return ActionDisposable {
                NotificationCenter.default.removeObserver(observer)
            }
        }
    }

    private static func key''')
    # Telegram's build-time PostboxImportCheck rejects new imports. The model
    # uses only TelegramEngine's publicly exposed wrapper types.
    model = model.replace('        UserDefaults.standard.set(try JSONEncoder().encode(self), forKey: Self.key(context))', '''        UserDefaults.standard.set(try JSONEncoder().encode(self), forKey: Self.key(context))
        NotificationCenter.default.post(name: Self.appearanceDidChange, object: Self.key(context))''')
    (root / ACCOUNT_LOCAL).write_text('import Foundation\nimport TelegramCore\nimport SwiftSignalKit\n\n' + model)

    # Replace the editor's example/mock headers with the original controls.
    # This preserves the stock appearance screen in genuine account-edit mode.
    for start, end in (
        ('                let profilePreviewSize = self.profilePreview.update(', '                var profileLogoContents:'),
        ('                let namePreviewSize = self.namePreview.update(', '                let nameColorSectionSize = self.nameColorSection.update('),
    ):
        data = editor.read_text()
        a = data.index(start)
        b = data.index(end, a)
        original = data[a:b]
        preview_condition = '                if !component.localPreview {\n'
        data = data[:a] + preview_condition + ''.join('    ' + line if line.strip() else line for line in original.splitlines(keepends=True)) + '''                } else {
                    self.profilePreview.view?.removeFromSuperview()
                    self.namePreview.view?.removeFromSuperview()
                    self.previewEdgeEffectView.alpha = 0.0
                }
''' + '\n' + data[b:]
        editor.write_text(data)
    for old, new in [
        ('footer: AnyComponent(MultilineTextComponent(\n                            text: .plain(previewFooterText),', 'footer: component.localPreview ? nil : AnyComponent(MultilineTextComponent(\n                            text: .plain(previewFooterText),'),
        ('footer: AnyComponent(MultilineTextComponent(\n                            text: .plain(NSAttributedString(\n                                string: component.localPreview ? "Local name and message appearance preview." : environment.strings.NameColor_ChatPreview_Description_Account,', 'footer: component.localPreview ? nil : AnyComponent(MultilineTextComponent(\n                            text: .plain(NSAttributedString(\n                                string: environment.strings.NameColor_ChatPreview_Description_Account,'),
        ('"Emoji status preview"', '"Emoji status"'),
        ('"Save preview"', '"Apply"'),
        ('"Profile preview"', '"Profile"'),
        ('"Name preview"', '"Name"'),
        ('"Could not save the local preview."', '"Could not save appearance."'),
    ]:
        data = editor.read_text()
        assert old in data, old
        editor.write_text(data.replace(old, new))
    data = editor.read_text().replace('"Collectible previews"', '"Collectibles"')
    editor.write_text(data)
    data = editor.read_text()
    old = "selectionUpdated: { [weak self] gift in\n"
    assert data.count(old) == 2
    # In both existing native collectible selection handlers.
    for marker in ('self.selectedProfileGift = gift', 'self.selectedNameGift = gift'):
        pos = data.index(marker)
        selection = data.rfind(old, 0, pos)
        # Add after the guard, before using the selected gift.
        # The profile and name closures use different indentation, so match the
        # first guard body using a regex instead of relying on its indentation.
        match = re.search(r'(selectionUpdated: \{ \[weak self\] gift in\n( +)guard let self[^\n]* else \{\n +return\n +\}\n)', data[selection:pos])
        assert match is not None
        a = selection + match.end()
        indent = match.group(2)
        data = data[:a] + indent + "if component.localPreview { self.rememberPreviewGift(gift) }\n" + data[a:]
    editor.write_text(data)

    for file, old, new in [
        (SETTINGS, '"Profile customization preview"', '"Profile customization"'),
        (GIFTS, '"Preview gifts"', '"Collectibles"'),
        (GIFTS, '"Choose a collectible to preview."', '"Choose a collectible."'),
    ]:
        replace(root, file, old, new)

    # Only use projected colors/status in rendering. Header's self.peer, action
    # buttons, editing content, real Premium checks and screen data stay genuine.
    replace(root, HEADER, '        self.state = state\n        self.peer = peer\n', '''        let localAppearance: LocalAppearancePreview?
        if !state.isEditing, (self.isMyProfile || self.isSettings), peer?.id == self.context.account.peerId {
            localAppearance = LocalAppearancePreview.load(self.context)
        } else {
            localAppearance = nil
        }
        let appearancePeer = localAppearance == nil ? peer : LocalAppearancePreview.renderedPeer(self.context, peer: peer)
        let appearanceStatus = appearancePeer?.emojiStatus
        let simulatedStatus = localAppearance != nil && appearanceStatus != peer?.emojiStatus

        self.state = state
        self.peer = peer
''')
    h = root / HEADER
    s = h.read_text()
    for old, new in [
        ('if let status = peer?.emojiStatus, case .starGift', 'if let status = appearanceStatus, case .starGift'),
        ('} else if let peer {\n            backgroundCoverSubject = .peer(peer)\n            if peer.effectiveProfileColor != nil {', '} else if let appearancePeer {\n            backgroundCoverSubject = .peer(appearancePeer)\n            if appearancePeer.effectiveProfileColor != nil {'),
        ('} else if let emojiStatus = peer.emojiStatus {\n                statusIcon', '} else if let emojiStatus = appearanceStatus {\n                statusIcon'),
        ('peer?.effectiveProfileColor', 'appearancePeer?.effectiveProfileColor'),
        ('if let emojiStatus = peer?.emojiStatus, case let .starGift', 'if let emojiStatus = appearanceStatus, case let .starGift'),
        ('if let status = peer?.emojiStatus, case let .starGift', 'if let status = appearanceStatus, case let .starGift'),
    ]:
        assert old in s, old
        s = s.replace(old, new)
    # Keep Telegram's genuine subscription badge. The configured local emoji
    # decoration uses the native renderer, without a custom marker or outline.
    s = s.replace('if let uniqueGiftSlug, !self.isSettings {', 'if simulatedStatus { return }\n                        if let uniqueGiftSlug, !self.isSettings {')
    assert s.count('if simulatedStatus { return }') == 2
    h.write_text(s)

    # Show the existing Gifts pane for an otherwise gift-less own profile.
    # Preserve the genuine counts, context and tab data.
    replace(root, DATA, '''                    if availablePanes != nil, profileGiftsContext != nil, let cachedData = peerView.cachedData as? CachedUserData {
                        if let starGiftsCount = cachedData.starGiftsCount, starGiftsCount > 0 {
                            availablePanes?.insert(.gifts, at: 1)
                        }
                    }''', '''                    if availablePanes != nil, profileGiftsContext != nil {
                        let realCount = (peerView.cachedData as? CachedUserData)?.starGiftsCount ?? 0
                        let hasArtwork = peerId == context.account.peerId && !(LocalAppearancePreview.load(context)?.giftSlugs.isEmpty ?? true)
                        if realCount > 0 || hasArtwork {
                            availablePanes?.insert(.gifts, at: 1)
                        }
                    }''')

    # Use the same grid layout and native GiftItemComponent, but keep decorative
    # artwork out of the server-backed inventory array and all owned-gift actions.
    def grid(old, new):
        replace(root, GRID, old, new)
    grid('    private var dataDisposable: Disposable?\n', '''    private var dataDisposable: Disposable?
    private let artworkReads = DisposableSet()
    private var artwork: [StarGift.UniqueGift] = []
''')
    grid('        self.emptyResultsClippingView.clipsToBounds = true\n', '''        if peerId == context.account.peerId, !canSelect, profileGifts.collectionId == nil {
            for slug in LocalAppearancePreview.load(context)?.giftSlugs ?? [] {
                self.artworkReads.add((context.engine.payments.getUniqueStarGift(slug: slug)
                |> deliverOnMainQueue).start(next: { [weak self] gift in
                    guard let self, !self.artwork.contains(where: { $0.id == gift.id }) else { return }
                    self.artwork.append(gift)
                    self.updateScrolling(transition: .immediate)
                    self.onContentUpdated()
                }, error: { _ in }))
            }
        }
        self.emptyResultsClippingView.clipsToBounds = true
''')
    grid('        self.dataDisposable?.dispose()\n', '        self.artworkReads.dispose()\n        self.dataDisposable?.dispose()\n')
    grid('        let optionSpacing: CGFloat = 10.0\n', '''        let actualGiftIds = Set(starsProducts.compactMap { product -> Int64? in
            if case let .unique(gift) = product.gift { return gift.id }
            return nil
        })
        let displayArtwork = !self.isReordering && !self.canSelect && !self.isCollection && self.profileGifts.currentState?.filter == .All
            ? self.artwork.filter { !actualGiftIds.contains($0.id) } : []
        let tileCount = starsProducts.count + displayArtwork.count
        let optionSpacing: CGFloat = 10.0
''')
    grid('min(starsProducts.count, defaultItemsInRow)', 'min(tileCount, defaultItemsInRow)')
    grid('        var removeIds: [AnyHashable] = []\n', '''        // Artwork tiles are native, animated collectible components, but opaque
        // to the inventory/action model. Public details identify the actual
        // owner; no additional visual decoration or custom marker is drawn.
        for gift in displayArtwork {
            let itemId = AnyHashable("artwork_" + gift.slug)
            if visibleBounds.intersects(itemFrame) {
                validIds.append(itemId)
                let visibleItem: ComponentView<Empty>
                if let (_, current) = self.starsItems[itemId] {
                    visibleItem = current
                } else {
                    visibleItem = ComponentView()
                    self.starsItems[itemId] = (nil, visibleItem)
                }
                let _ = visibleItem.update(
                    transition: transition,
                    component: AnyComponent(GiftItemComponent(
                        context: self.context,
                        style: .glass,
                        theme: params.presentationData.theme,
                        strings: params.presentationData.strings,
                        subject: .uniqueGift(gift: gift, price: nil),
                        ribbon: GiftItemComponent.Ribbon(text: "#\\(gift.number)", font: .monospaced, color: .blue),
                        mode: .profile,
                        tintsColors: self.tintsColors,
                        baseTheme: self.tintsColors ? self.baseTheme?() : nil,
                        glassBackground: self.tintsColors,
                        action: { [weak self] in
                            guard let self else { return }
                            // The public gift detail retains the actual owner and
                            // receives no owned-gift reference or profile context.
                            self.parentController?.push(GiftViewScreen(context: self.context, subject: .uniqueGift(gift, nil)))
                        }
                    )),
                    environment: {},
                    containerSize: starsOptionSize
                )
                if let view = visibleItem.view {
                    if view.superview == nil { self.addSubview(view) }
                    view.accessibilityHint = "Decorative collectible, not owned"
                    transition.setFrame(view: view, frame: itemFrame)
                }
            }
            itemFrame.origin.x += itemFrame.width + optionSpacing
            if itemFrame.maxX > params.size.width {
                itemFrame.origin.x = itemsSideInset
                itemFrame.origin.y += starsOptionSize.height + optionSpacing
            }
        }

        var removeIds: [AnyHashable] = []
''')
    grid('ceil(CGFloat(starsProducts.count) / CGFloat(defaultItemsInRow))', 'ceil(CGFloat(tileCount) / CGFloat(defaultItemsInRow))')


PROFILE_V2 = 'submodules/TelegramUI/Components/PeerInfo/ProfileScreen/Sources/'
CHAT = 'submodules/TelegramUI/Components/Chat/'
CHATLIST = 'submodules/ChatListUI/Sources/'
COMPONENTS = 'submodules/TelegramUI/Components/'

# Every path is native rendering code, never a peer store, request constructor,
# subscription check, wallet, gift transaction, or account identity editor.
CROSS_SCREEN_FILES = [
    PROFILE_V2 + 'ProfileSnapshotAdapter.swift',
    PROFILE_V2 + 'ProfileScreenComponent.swift',
    PROFILE_V2 + 'ProfileScreenInitialData.swift',
    PROFILE_V2 + 'Settings/SettingsScreenComponent.swift',
    CHATLIST + 'ChatListController.swift',
    COMPONENTS + 'ChatList/ChatListV2Screen/Sources/ChatListV2HeaderModel.swift',
    CHATLIST + 'Node/ChatListItem.swift',
    'submodules/ContactsPeerItem/Sources/ContactsPeerItem.swift',
    COMPONENTS + 'Stories/PeerListItemComponent/Sources/PeerListItemComponent.swift',
    COMPONENTS + 'PeerInfo/AccountPeerContextItem/Sources/AccountPeerContextItem.swift',
    CHAT + 'ChatMessageBubbleItemNode/Sources/ChatMessageBubbleItemNode.swift',
    CHAT + 'ChatMessageReplyInfoNode/Sources/ChatMessageReplyInfoNode.swift',
    CHAT + 'ChatMessageAttachedContentNode/Sources/ChatMessageAttachedContentNode.swift',
    CHAT + 'ChatMessageRichDataBubbleContentNode/Sources/ChatMessageRichDataBubbleContentNode.swift',
    CHAT + 'ChatMessageTextBubbleContentNode/Sources/ChatMessageTextBubbleContentNode.swift',
    CHAT + 'ChatMessageItemView/Sources/ChatMessageBubblelessHeaderNode.swift',
    CHAT + 'ChatMessageForwardInfoNode/Sources/ChatMessageForwardInfoNode.swift',
]


def apply_cross_screen_appearance(root):
    def edit(file, old, new, count=1):
        path = root / file
        data = path.read_text()
        if data.count(old) != count:
            raise RuntimeError(f'{file}: expected {count} appearance anchors, got {data.count(old)}')
        path.write_text(data.replace(old, new))

    def projected(context, peer):
        return f'LocalAppearancePreview.renderedPeer({context}, peer: {peer})'

    # Profile v2: the native snapshot adapter, pattern, and initial emoji
    # prefetch use the rendering projection. The data model is unchanged.
    adapter = CROSS_SCREEN_FILES[0]
    edit(adapter, '        let isSuspiciousPeer = cachedUserData?.isSuspiciousPeer ?? false\n',
        '        let isSuspiciousPeer = cachedUserData?.isSuspiciousPeer ?? false\n'
        '        let appearancePeer = LocalAppearancePreview.renderedPeer(context, peer: peer) ?? peer\n')
    edit(adapter, 'if let emojiStatus = peer.emojiStatus, !isSuspiciousPeer',
        'if let emojiStatus = appearancePeer.emojiStatus, !isSuspiciousPeer')
    edit(adapter, 'if case .standard = look, let profileColor = peer.profileColor',
        'if case .standard = look, let profileColor = appearancePeer.profileColor')
    edit(CROSS_SCREEN_FILES[1], 'self.core.updateHeaderPattern(peer: component.data?.peer,',
        f'self.core.updateHeaderPattern(peer: {projected("component.context", "component.data?.peer")},')
    edit(CROSS_SCREEN_FILES[1], '            var uniqueGiftSlug: String?\n            // The status the header shows:',
        '''            if let peer = component.data?.peer, peer.id == component.context.account.peerId,
                LocalAppearancePreview.renderedPeer(component.context, peer: peer)?.emojiStatus != peer.emojiStatus {
                return
            }
            var uniqueGiftSlug: String?
            // The status the header shows:''')
    edit(CROSS_SCREEN_FILES[2], 'ProfileScreenInitialData.markFileIds(peer: firstData.peer)',
        f'ProfileScreenInitialData.markFileIds(peer: {projected("context", "firstData.peer")})')
    edit(CROSS_SCREEN_FILES[3], 'core.updateHeaderPattern(peer: data.peer,',
        f'core.updateHeaderPattern(peer: {projected("component.context", "data.peer")},')

    # Both versions of the chat-list navigation title. Combine the genuine
    # account subscription with the local change signal for immediate updates.
    for file in CROSS_SCREEN_FILES[4:6]:
        edit(file,
            '''peerStatus = context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId))
            |> map { peer -> NetworkStatusTitle.Status? in''',
            '''peerStatus = combineLatest(
                context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId)),
                LocalAppearancePreview.updates(context)
            )
            |> map { peer, _ -> NetworkStatusTitle.Status? in''')
        edit(file, 'if let emojiStatus = user.emojiStatus {',
            f'if let emojiStatus = {projected("context", "peer")}?.emojiStatus {{')

    edit(CROSS_SCREEN_FILES[6], 'else if let emojiStatus = peer.emojiStatus {',
        f'else if let emojiStatus = {projected("item.context", "peer")}?.emojiStatus {{', count=2)
    edit(CROSS_SCREEN_FILES[7], 'else if let emojiStatus = peer.emojiStatus, !item.isAd',
        f'else if let emojiStatus = {projected("item.context", "peer")}?.emojiStatus, !item.isAd')
    edit(CROSS_SCREEN_FILES[8], 'else if let emojiStatus = peer.emojiStatus {',
        f'else if let emojiStatus = {projected("component.context", "peer")}?.emojiStatus {{')
    # This account switcher has a separate account argument. Only the current
    # signed-in account matches the shared projection's explicit peer-id guard.
    edit(CROSS_SCREEN_FILES[9], 'if let emojiStatus = user.emojiStatus {',
        f'if let emojiStatus = {projected("self.item.context", "self.item.peer")}?.emojiStatus {{')

    # Native author headers, reply snippets, forwarded names, and inline
    # message decorations. The actual Message and Peer models are untouched.
    bubble = CROSS_SCREEN_FILES[10]
    edit(bubble, 'switch effectiveAuthor.nameColor {',
        f'switch {projected("item.context", "EnginePeer(effectiveAuthor)")}?.nameColor {{', count=2)
    edit(bubble, 'else if let emojiStatus = effectiveAuthor.emojiStatus {',
        f'else if let emojiStatus = {projected("item.context", "EnginePeer(effectiveAuthor)")}?.emojiStatus {{')
    edit(bubble, '            if case let .starGift(_, _, _, slug, _, _, _, _, _) = peer.emojiStatus?.content {',
        '''            if peer.id == item.context.account.peerId,
                LocalAppearancePreview.renderedPeer(item.context, peer: EnginePeer(peer))?.emojiStatus != peer.emojiStatus {
                return
            }
            if case let .starGift(_, _, _, slug, _, _, _, _, _) = peer.emojiStatus?.content {''')
    for file, context in [(CROSS_SCREEN_FILES[11], 'arguments.context'), (CROSS_SCREEN_FILES[12], 'context')]:
        edit(file, 'switch author?.nameColor {',
            f'switch {projected(context, "author.map { EnginePeer($0) }")}?.nameColor {{')
        edit(file, 'let backgroundEmojiId = author?.backgroundEmojiId',
            f'let backgroundEmojiId = {projected(context, "author.map { EnginePeer($0) }")}?.backgroundEmojiId')
    for file in CROSS_SCREEN_FILES[13:15]:
        edit(file, 'switch author?.nameColor {',
            f'switch {projected("item.context", "author.map { EnginePeer($0) }")}?.nameColor {{')
    edit(CROSS_SCREEN_FILES[15], 'switch author.nameColor {',
        f'switch {projected("item.context", "author")}?.nameColor {{')
    edit(CROSS_SCREEN_FILES[16], 'if let nameColor = peer?.nameColor {',
        f'if let nameColor = {projected("context", "peer")}?.nameColor {{')


def apply_marked_self_profile(root):
    # The only view allowed to render demo identity is My Profile. Settings
    # also uses the snapshot adapter, so its default deliberately stays off.
    adapter = CROSS_SCREEN_FILES[0]
    screen = CROSS_SCREEN_FILES[1]
    replace(root, adapter,
        'isMyProfile: Bool = false, canTranslateText:',
        'isMyProfile: Bool = false, showDemo: Bool = false, canTranslateText:')
    replace(root, adapter,
        '        let title = peer.displayTitle(strings: strings, displayOrder: presentationData.nameDisplayOrder)',
        '''        let demo = showDemo && isMyProfile && peer.id == context.account.peerId ? LocalAppearancePreview.load(context) : nil
        let actualTitle = peer.displayTitle(strings: strings, displayOrder: presentationData.nameDisplayOrder)
        let title = demo?.demoDisplayName ?? actualTitle''')
    replace(root, adapter,
        '            self.statusText = strings.Presence_online',
        '            self.statusText = demo == nil ? strings.Presence_online : "Demo profile · " + strings.Presence_online')
    replace(root, adapter,
        '            isPremium: peer.isPremium,',
        '            isPremium: peer.isPremium || demo?.premium == true,')
    replace(root, adapter,
        '        let badge = badges.credibility',
        '        let badge: ProfileBadge? = badges.credibility ?? (demo?.premium == true && !premiumConfiguration.isPremiumDisabled && !isSuspiciousPeer ? .premium : nil)')
    replace(root, adapter,
        '        // Today\'s mute menu reads the thread\'s settings, else the peer\'s:',
        '''        if let aliases = demo?.demoAliases, let main = aliases.first {
            usernames = ProfileUsernames(main: main, additional: Array(aliases.dropFirst()))
        }

        // Today's mute menu reads the thread's settings, else the peer's:''')
    replace(root, adapter,
        '            phone: user.phone.flatMap { $0.isEmpty ? nil : formatPhoneNumber(context: context, number: $0) },',
        '            phone: demo?.demoPhone ?? user.phone.flatMap { $0.isEmpty ? nil : formatPhoneNumber(context: context, number: $0) },')
    replace(root, screen,
        'profileEntryIsMyProfile(self.controller?.entry ?? .generic), canTranslateText:',
        'profileEntryIsMyProfile(self.controller?.entry ?? .generic), showDemo: !self.isEditing, canTranslateText:')
    # Suppress all actions in the demo identity rows; use the actual identity
    # in the normal edit workflow, links, QR codes, share and payment flows.
    replace(root, screen,
        'strings: PresentationStrings, colors: ProfileInfoCardView.Colors) -> [(row: ProfileInfoCardView.Row, interaction: ProfileRowInteraction)]',
        'strings: PresentationStrings, colors: ProfileInfoCardView.Colors, demo: LocalAppearancePreview? = nil) -> [(row: ProfileInfoCardView.Row, interaction: ProfileRowInteraction)]')
    replace(root, screen,
        '            let interaction = profileRowInteraction(row, context: rowContext)',
        '''            let isDemoIdentity: Bool
            switch row {
            case .phone:
                isDemoIdentity = demo?.demoPhone != nil
            case .username:
                isDemoIdentity = !(demo?.demoAliases.isEmpty ?? true)
            default:
                isDemoIdentity = false
            }
            let interaction: ProfileRowInteraction
            if isDemoIdentity {
                if case let .username(main, _) = row,
                    let url = LocalAppearancePreview.fragmentUsernameURL(main) {
                    interaction = ProfileRowInteraction(tap: .perform(.openVerificationLink(url)), menu: [])
                } else {
                    interaction = ProfileRowInteraction(tap: .none, menu: [])
                }
            } else {
                interaction = profileRowInteraction(row, context: rowContext)
            }''')
    path = root / screen
    data = path.read_text()
    old = '                if let extra {\n                    extraText = ProfileScreenComponent.entityText(extra, entities: generateTextEntities(extra, enabledTypes: [.mention]),'
    assert data.count(old) == 2
    # Username mentions remain clickable, but the click routes only to public reference URLs.
    # The other original extra-text branch is not changed.
    replace(root, screen,
        '            if isExtra, case let .mention(mention) = item {',
        """            if id == "username", isExtra, case let .mention(mention) = item,
                self.snapshot?.isMyProfile == true, !self.isEditing,
                component.data?.peer?.id == component.context.account.peerId,
                let demo = LocalAppearancePreview.load(component.context), !demo.demoAliases.isEmpty {
                let alias = mention.hasPrefix("@") ? String(mention.dropFirst()) : mention
                if case .tap = action,
                    demo.demoAliases.contains(where: { $0.caseInsensitiveCompare(alias) == .orderedSame }),
                    let url = LocalAppearancePreview.fragmentUsernameURL(alias) {
                    controller.actionRouter.perform(.openVerificationLink(url), source: .row(id, self.infoCardView))
                }
                return
            }
            if isExtra, case let .mention(mention) = item {""")
    replace(root, screen,
        'let infoRows = ProfileScreenComponent.infoRows(content.infoRows, rowContext: snapshot.rowContext, textContext: textContext, strings: environment.strings, colors: .textSentinels)',
        '''let demo = snapshot.isMyProfile && !self.isEditing && component.data?.peer?.id == component.context.account.peerId ? LocalAppearancePreview.load(component.context) : nil
                let infoRows = ProfileScreenComponent.infoRows(content.infoRows, rowContext: snapshot.rowContext, textContext: textContext, strings: environment.strings, colors: .textSentinels, demo: demo)''')
    replace(root, screen,
        '            if let peer = component.data?.peer, peer.id == component.context.account.peerId,\n                LocalAppearancePreview.renderedPeer',
        '''            if self.snapshot?.isMyProfile == true, let peer = component.data?.peer, peer.id == component.context.account.peerId,
                LocalAppearancePreview.load(component.context)?.premium == true, !peer.isPremium {
                return
            }
            if let peer = component.data?.peer, peer.id == component.context.account.peerId,
                LocalAppearancePreview.renderedPeer''')
    # Legacy profile: mark the actual My Profile header, never Settings.
    replace(root, HEADER, '            titleStringText = title\n',
        '''            if self.isMyProfile, !self.isSettings, let localAppearance {
                title = localAppearance.demoDisplayName ?? title
            }
            titleStringText = title
''')
    replace(root, HEADER,
        '                subtitleStringText = presentationData.strings.Presence_online',
        '                subtitleStringText = localAppearance == nil ? presentationData.strings.Presence_online : "Demo profile · " + presentationData.strings.Presence_online')
    replace(root, HEADER,
        'else if peer.isPremium && !premiumConfiguration.isPremiumDisabled && (peer.id != self.context.account.peerId || self.isSettings || self.isMyProfile)',
        'else if (peer.isPremium || (self.isMyProfile && !self.isSettings && localAppearance?.premium == true)) && !premiumConfiguration.isPremiumDisabled && (peer.id != self.context.account.peerId || self.isSettings || self.isMyProfile)')
    replace(root, HEADER,
        '            if peer.isVerified {\n                credibilityIcon = .verified',
        '''            if self.isMyProfile, !self.isSettings, localAppearance?.premium == true,
                !premiumConfiguration.isPremiumDisabled, !peer.isFake, !peer.isScam {
                credibilityIcon = .premium
            }
            if peer.isVerified {
                credibilityIcon = .verified''')
    # Existing native info rows, no new section and no fake account actions.
    legacy_items = 'submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/PeerInfoProfileItems.swift'
    replace(root, legacy_items,
        '        if let phone = user.phone {\n            let formattedPhone = formatPhoneNumber(context: context, number: phone)',
        '''        let demo = isMyProfile && user.id == context.account.peerId ? LocalAppearancePreview.load(context) : nil
        if let phone = demo?.demoPhone {
            items[currentPeerInfoSection]!.append(PeerInfoScreenLabeledValueItem(
                id: ItemPhoneNumber, label: presentationData.strings.ContactInfo_PhoneLabelMobile,
                text: phone, textColor: .accent, action: nil,
                requestLayout: { animated in interaction.requestLayout(animated) }
            ))
        } else if let phone = user.phone {
            let formattedPhone = formatPhoneNumber(context: context, number: phone)''')
    replace(root, legacy_items,
        '        if let mainUsername = user.addressName {\n            var additionalUsernames: String?',
        '''        if let aliases = demo?.demoAliases, let main = aliases.first {
            let additional = Array(aliases.dropFirst())
            items[currentPeerInfoSection]!.append(PeerInfoScreenLabeledValueItem(
                id: ItemUsername, label: presentationData.strings.Profile_Username,
                text: "@" + main,
                additionalText: additional.isEmpty ? nil : presentationData.strings.Profile_AdditionalUsernames(additional.map { "@" + $0 }.joined(separator: ", ")).string,
                textColor: .accent,
                action: { _, _ in
                    if let url = LocalAppearancePreview.fragmentUsernameURL(main),
                        let navigationController = interaction.getController()?.navigationController as? NavigationController {
                        context.sharedContext.openExternalUrl(context: context, urlContext: .generic, url: url, forceExternal: false, presentationData: presentationData, navigationController: navigationController, dismissInput: {})
                    }
                }, linkItemAction: { type, item, _, _, _ in
                    if case .tap = type, case let .mention(username) = item,
                        let url = LocalAppearancePreview.fragmentUsernameURL(username),
                        let navigationController = interaction.getController()?.navigationController as? NavigationController {
                        context.sharedContext.openExternalUrl(context: context, urlContext: .generic, url: url, forceExternal: false, presentationData: presentationData, navigationController: navigationController, dismissInput: {})
                    }
                },
                requestLayout: { animated in interaction.requestLayout(animated) }
            ))
        } else if let mainUsername = user.addressName {
            var additionalUsernames: String?''')


# Extra rendering paths for the marked own profile and simulated balances.
DEMO_DISPLAY_FILES = [
    PROFILE_V2 + 'PageCore/ProfilePageCore.swift',
    PROFILE_V2 + 'PageCore/ProfilePageCore+Layout.swift',
    PROFILE_V2 + 'PageCore/ProfilePageCore+Avatar.swift',
    PROFILE_V2 + 'PageCore/ProfilePageCore+Photo.swift',
    COMPONENTS + 'Stars/StarsTransactionsScreen/Sources/StarsTransactionsScreen.swift',
    COMPONENTS + 'Stars/StarsTransactionsScreen/Sources/StarsBalanceComponent.swift',
]

def apply_demo_avatar_and_stars(root):
    core, layout, avatar, photo, stars, balance = DEMO_DISPLAY_FILES
    screen = CROSS_SCREEN_FILES[1]
    replace(root, core, '    var snapshot: ProfileSnapshot?\n', '''    var snapshot: ProfileSnapshot?
    // A public picture is rendered only on the marked My Profile screen.
    // The true account peer continues to supply all actions and account data.
    var demoAvatarPeer: EnginePeer?
    var demoAvatarLookupKey: String?
    let demoAvatarLookup = MetaDisposable()
''')
    replace(root, core, '    deinit {\n        self.storyListDisposable?.dispose()', '    deinit {\n        self.demoAvatarLookup.dispose()\n        self.storyListDisposable?.dispose()')
    replace(root, avatar, 'extension ProfilePageCore {\n', '''extension ProfilePageCore {
    func updateDemoAvatar(context: AccountContext, peer: EnginePeer?, enabled: Bool) {
        let source: String?
        if enabled, peer?.id == context.account.peerId,
            let username = LocalAppearancePreview.load(context)?.importedSourceUsername,
            username.range(of: "^[A-Za-z0-9_]{3,32}$", options: .regularExpression) != nil {
            source = username.lowercased()
        } else {
            source = nil
        }
        let key = source.map { String(context.account.id.int64) + ":" + $0 }
        guard key != self.demoAvatarLookupKey else { return }
        self.demoAvatarLookupKey = key
        self.demoAvatarPeer = nil
        self.demoAvatarLookup.set(nil)
        guard let source else { return }
        let lookup = context.engine.peers.resolvePeerByName(name: source, referrer: nil, ageLimit: 0)
        |> filter { result in
            if case .result = result { return true }
            return false
        }
        |> take(1)
        |> deliverOnMainQueue
        self.demoAvatarLookup.set(lookup.start(next: { [weak self] result in
            guard let self, self.demoAvatarLookupKey == key,
                case let .result(peer) = result, let peer, case .user = peer,
                peer.id != context.account.peerId,
                peer.addressName?.lowercased() == source || peer.usernames.contains(where: {
                    $0.flags.contains(.isActive) && $0.username.lowercased() == source
                }) else { return }
            self.demoAvatarPeer = peer
            if !self.isUpdating {
                self.host?.pageCoreNeedsUpdate(transition: .immediate)
            }
        }))
    }

''')
    replace(root, screen, '            if self.avatarUpload?.mode == .custom {\n                self.snapshot?.editPhoto.isUploadingCustom = true', '''            self.core.updateDemoAvatar(context: component.context, peer: component.data?.peer, enabled: self.snapshot?.isMyProfile == true && !self.isEditing)
            if self.avatarUpload?.mode == .custom {
                self.snapshot?.editPhoto.isUploadingCustom = true''')
    # Only the round avatar's native render input changes. Do not bind the
    # actual profile's gallery, story ring, edit actions or identity to it.
    replace(root, layout, '        self.headerView.update(context: context, peer: page.headerPeer, snapshot:', '''        let headerPeer = snapshot.isMyProfile && !self.isEditing ? (self.demoAvatarPeer ?? page.headerPeer) : page.headerPeer
        self.headerView.update(context: context, peer: headerPeer, snapshot:''')
    replace(root, layout, 'self.headerView.updateStoryRing(self.isEditing ? nil : self.storyRing,', 'self.headerView.updateStoryRing(self.isEditing || self.demoAvatarPeer != nil ? nil : self.storyRing,')
    replace(root, avatar, '    func avatarTap(scroll: CGFloat) -> ProfileAvatarTap? {\n', '''    func avatarTap(scroll: CGFloat) -> ProfileAvatarTap? {
        if self.demoAvatarPeer != nil && !self.isEditing { return nil }
''')
    replace(root, avatar, '    func avatarMenuEntries() -> [ProfileMenuEntry] {\n', '''    func avatarMenuEntries() -> [ProfileMenuEntry] {
        if self.demoAvatarPeer != nil && !self.isEditing { return [] }
''')
    replace(root, photo, '        return self.peer?.smallProfileImage != nil && self.controller?.pageThread == nil', '        return (self.isEditing || self.demoAvatarPeer == nil) && self.peer?.smallProfileImage != nil && self.controller?.pageThread == nil')
    replace(root, screen, '                let hasPhoto = component.data?.peer?.smallProfileImage != nil\n                if !self.didDecideInitialExpansion', '                let hasPhoto = self.core.hasPhoto\n                if !self.didDecideInitialExpansion')

    # Use the existing Stars card's native glyph, number and caption.
    # A separate optional render value is never assigned to the live StarsContext.
    # The folded header uses the same display value and clearly identifies it.
    replace(root, stars, '            let topBalanceTitleSize = self.topBalanceTitleView.update(', '''            let simulatedCount: StarsAmount?
            if !component.starsContext.ton,
                let accountStars = component.context.starsContext,
                accountStars === component.starsContext,
                let draft = LocalAppearancePreview.load(component.context) {
                simulatedCount = StarsAmount(value: max(0, draft.simulatedStars), nanos: 0)
            } else {
                simulatedCount = nil
            }
            let topBalanceTitleSize = self.topBalanceTitleView.update(''')
    replace(root, stars,
        'string: environment.strings.Stars_Intro_Balance,',
        'string: simulatedCount == nil ? environment.strings.Stars_Intro_Balance : "Simulated",')
    replace(root, stars,
        'formattedBalance = formatStarsAmountText(self.starsState?.balance ?? StarsAmount.zero,',
        'formattedBalance = formatStarsAmountText(simulatedCount ?? self.starsState?.balance ?? StarsAmount.zero,')
    replace(root, stars,
        '                            ) : nil\n                        )\n                    ))]',
        '                            ) : nil,\n                            simulatedCount: simulatedCount\n                        )\n                    ))]')
    replace(root, balance,
        '    let count: StarsAmount\n',
        '    let count: StarsAmount\n    let simulatedCount: StarsAmount?\n')
    replace(root, balance,
        '        additionalAction: AnyComponent<Empty>? = nil\n',
        '        additionalAction: AnyComponent<Empty>? = nil,\n        simulatedCount: StarsAmount? = nil\n')
    replace(root, balance, '        self.count = count\n',
        '        self.count = count\n        self.simulatedCount = simulatedCount\n')
    replace(root, balance, '        if lhs.count != rhs.count {',
        '        if lhs.count != rhs.count || lhs.simulatedCount != rhs.simulatedCount {')
    replace(root, balance,
        'formattedLabel = formatStarsAmountText(component.count,',
        'formattedLabel = formatStarsAmountText(component.simulatedCount ?? component.count,')
    replace(root, balance,
        '                if let rate = component.rate {\n                    subtitleText =',
        '                if component.simulatedCount != nil {\n                    subtitleText = "Simulated balance · not spendable"\n                } else if let rate = component.rate {\n                    subtitleText =')
    # No extra footer or fake balance row in the Gifts tab. Native purchase views
    # continue using only the actual balance and ownership.


def apply(root):
    version = json.loads((root / 'versions.json').read_text())
    if version['app'] != '13.5' or version['xcode'] != '27.1':
        raise RuntimeError('Unexpected upstream version; review before applying the source changes.')
    apply_build_compatibility(root)
    apply_native_appearance(root)
    apply_native_gift_picker(root)
    apply_settings_entry(root)
    apply_live_profile(root)
    apply_cross_screen_appearance(root)
    apply_marked_self_profile(root)
    apply_demo_avatar_and_stars(root)
    if sys.platform == 'darwin':
        subprocess.run(['xcrun', 'swiftc', '-frontend', '-parse', *[str(root / name) for name in (USER, PROFILE, GIFTS, SETTINGS, EMOJI_PICKER, ACCOUNT_LOCAL, HEADER, DATA, GRID, "submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/PeerInfoProfileItems.swift", *CROSS_SCREEN_FILES, *DEMO_DISPLAY_FILES)]], check=True)
    print('Applied native local appearance changes to the clean Telegram sources.')

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('source', type=Path)
    apply(parser.parse_args().source.resolve())
