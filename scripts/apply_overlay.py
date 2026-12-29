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
        private var previewPremium = false
        private var previewStarsText = ""
        private var previewGiftInput = ""
        private var previewGiftSlugs: [String] = []
        private var previewGifts: [StarGift.UniqueGift] = []
        private let localReads = DisposableSet()
        private let localGiftLookup = MetaDisposable()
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
                premium: self.previewPremium,
                simulatedStars: Int64(self.previewStarsText) ?? 0,
                giftSlugs: self.previewGiftSlugs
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
                self.previewPremium = stored.premium
                self.previewStarsText = String(stored.simulatedStars)
                self.previewGiftSlugs = stored.giftSlugs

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
            let slug = raw.hasPrefix("https://t.me/nft/") ? String(raw.dropFirst("https://t.me/nft/".count)) : raw
            guard slug.range(of: "^[A-Za-z0-9]+-[0-9]+$", options: .regularExpression) != nil else {
                self.localGiftError("Enter a Telegram collectible link or its exact slug.")
                return
            }
            self.localGiftLookup.set((component.context.engine.payments.getUniqueStarGift(slug: slug)
            |> deliverOnMainQueue).start(next: { [weak self] gift in
                self?.rememberPreviewGift(gift)
            }, error: { [weak self] _ in
                self?.localGiftError("Telegram could not load this collectible. Check its link and try again.")
            }))
        }

        private func localControls(component: UserAppearanceScreenComponent, environment: EnvironmentType, resolved: ResolvedState) -> [AnyComponentWithIdentity<Empty>] {
            let theme = environment.theme
            func title(_ text: String) -> AnyComponent<Empty> {
                return AnyComponent(MultilineTextComponent(text: .plain(NSAttributedString(string: text, font: Font.regular(17.0), textColor: theme.list.itemPrimaryTextColor))))
            }
            return [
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
                AnyComponentWithIdentity(id: "localPremium", component: AnyComponent(ListActionItemComponent(
                    theme: theme, style: .glass, title: title("Premium appearance preview"),
                    accessory: .toggle(ListActionItemComponent.Toggle(style: .regular, isOn: self.previewPremium, action: { [weak self] value in
                        self?.previewPremium = value
                        self?.state?.updated(transition: .immediate)
                    })),
                    action: nil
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
                    placeholder: "Collectible link or slug", characterLimit: 160,
                    autocapitalizationType: .none, autocorrectionType: .no, returnKeyType: .go,
                    updated: { [weak self] text in self?.previewGiftInput = text },
                    onReturn: { [weak self] in self?.importPreviewGift() }
                ))),
                AnyComponentWithIdentity(id: "localLoadGift", component: AnyComponent(ListActionItemComponent(
                    theme: theme, style: .glass, title: title("Load collectible preview"),
                    action: { [weak self] _ in self?.importPreviewGift() }
                )))
            ]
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
    edit('''                            showBackground: true
                        ),''',
         '''                            showBackground: true,
                            simulatedPremium: component.localPreview && self.previewPremium
                        ),''')
    edit('''                let previewFooterRawText = environment.strings.ProfileColorSetup_ProfileColorPreviewInfo.replacingOccurrences''',
         '''                let previewFooterRawText = (component.localPreview ? "Appearance preview only. Subscription, ownership and balances are unchanged." : environment.strings.ProfileColorSetup_ProfileColorPreviewInfo).replacingOccurrences''')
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

    replace(root, PROFILE, '    let showBackground: Bool\n', '    let showBackground: Bool\n    let simulatedPremium: Bool\n')
    replace(root, PROFILE, 'nameDisplayOrder: PresentationPersonNameOrder, showBackground: Bool) {',
            'nameDisplayOrder: PresentationPersonNameOrder, showBackground: Bool, simulatedPremium: Bool = false) {')
    replace(root, PROFILE, '        self.showBackground = showBackground\n',
            '        self.showBackground = showBackground\n        self.simulatedPremium = simulatedPremium\n')
    replace(root, PROFILE, '        if lhs.showBackground != rhs.showBackground {',
            '        if lhs.showBackground != rhs.showBackground || lhs.simulatedPremium != rhs.simulatedPremium {')
    replace(root, PROFILE, 'peer.isPremium && !premiumConfiguration.isPremiumDisabled',
            '(peer.isPremium || item.simulatedPremium) && !premiumConfiguration.isPremiumDisabled')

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

def apply(root):
    version = json.loads((root / 'versions.json').read_text())
    if version['app'] != '13.5' or version['xcode'] != '27.1':
        raise RuntimeError('Unexpected upstream version; review before applying the source changes.')
    apply_build_compatibility(root)
    apply_native_appearance(root)
    apply_native_gift_picker(root)
    apply_settings_entry(root)
    if sys.platform == 'darwin':
        subprocess.run(['xcrun', 'swiftc', '-frontend', '-parse', *[str(root / name) for name in (USER, PROFILE, GIFTS, SETTINGS, EMOJI_PICKER)]], check=True)
    print('Applied native local appearance changes to the clean Telegram sources.')

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('source', type=Path)
    apply(parser.parse_args().source.resolve())
