#!/usr/bin/env python3
"""Apply auditable custom code to the exact Telegram 13.5 source snapshot."""
from pathlib import Path
import argparse, json, shutil, re

BASE = Path(__file__).resolve().parents[1]

def replace(root, relative, old, new):
    path = root / relative
    data = path.read_text(encoding='utf-8')
    if data.count(old) != 1:
        raise RuntimeError(f'{relative}: expected one exact upstream anchor, got {data.count(old)}')
    path.write_text(data.replace(old, new, 1), encoding='utf-8')

def apply_live_profile(root):
    """Install presentation-only changes on the real legacy and v2 profile pages."""
    peer = 'submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/'
    v2 = 'submodules/TelegramUI/Components/PeerInfo/ProfileScreen/Sources/'
    legacy_header = peer+'PeerInfoHeaderNode.swift'
    replace(root, legacy_header, 'import Foundation\n', 'import Foundation\nimport SettingsUI\n')
    replace(root, legacy_header,
        '        let backgroundCoverSubject: PeerInfoCoverComponent.Subject?\n',
        '        let studioAppearance = self.isMyProfile && peer?.id == self.context.account.peerId && !state.isEditing ? studioProfileAppearance(accountKey: String(self.context.account.id.int64)) : nil\n        let backgroundCoverSubject: PeerInfoCoverComponent.Subject?\n')
    replace(root, legacy_header,
        '        var hasBackground = false\n        if let status = peer?.emojiStatus, case .starGift = status.content {',
        '''        var hasBackground = false
        if let appearance = studioAppearance {
            backgroundCoverSubject = .custom(studioDisplayColor(appearance.colors[0]), studioDisplayColor(appearance.colors[1]), nil, nil)
            hasBackground = true
        } else if let status = peer?.emojiStatus, case .starGift = status.content {''')
    replace(root, legacy_header,
        '        let regularNavigationContentsSecondaryColor: UIColor\n        if let emojiStatus = peer?.emojiStatus, case let .starGift',
        '''        let regularNavigationContentsSecondaryColor: UIColor
        if let appearance = studioAppearance {
            let mainColor = studioDisplayColor(appearance.colors[0])
            regularNavigationContentsSecondaryColor = UIColor(white: 1.0, alpha: 0.75)
            regularContentButtonBackgroundColor = UIColor(white: 1.0, alpha: 0.20).blendOver(background: mainColor)
            regularHeaderButtonBackgroundColor = UIColor(white: 1.0, alpha: 0.25).blendOver(background: mainColor)
            hasCoverColor = true
        } else if let emojiStatus = peer?.emojiStatus, case let .starGift''')
    for name in ('regularNavigationContentsAccentColor', 'regularNavigationContentsPrimaryColor', 'regularContentButtonForegroundColor'):
        original = next(line for line in (root / legacy_header).read_text().splitlines() if f'let {name}: UIColor =' in line)
        replace(root, legacy_header, original, original.replace('peer?.effectiveProfileColor != nil ?', '(studioAppearance != nil || peer?.effectiveProfileColor != nil) ?'))
    replace(root, legacy_header, '            titleStringText = title\n', '            titleStringText = studioAppearance.map { $0.name.isEmpty ? title : $0.name } ?? title\n')
    replace(root, legacy_header, '                subtitleStringText = subtitle\n', '                subtitleStringText = subtitle + (studioAppearance.map { " · " + $0.status } ?? "")\n')
    replace(root, legacy_header, '                subtitleStringText = presentationData.strings.Presence_online\n', '                subtitleStringText = presentationData.strings.Presence_online + (studioAppearance.map { " · " + $0.status } ?? "")\n')
    legacy_rows = peer+'PeerInfoProfileItems.swift'
    replace(root, legacy_rows, 'import Foundation\n', 'import Foundation\nimport SettingsUI\n')
    replace(root, legacy_rows,'    case peerInfo\n    case agentProviders\n','    case studioAppearance\n    case peerInfo\n    case agentProviders\n')
    replace(root, legacy_rows,
        '    var result: [(AnyHashable, [PeerInfoScreenItem])] = []\n    for section in InfoSection.allCases {',
        '''    if isMyProfile, data.peer?.id == context.account.peerId {
        let accountKey = String(context.account.id.int64)
        if let look = studioProfileAppearance(accountKey: accountKey) {
            if !look.collectibleNames.isEmpty {
                let names = look.collectibleNames.prefix(3).joined(separator: " · ")
                items[.studioAppearance]!.append(PeerInfoScreenLabeledValueItem(id: "studioCollection", label: "Local collection · not owned", text: names + (look.collectibleNames.count > 3 ? " …" : "") + " · See Gifts", textBehavior: .multiLine(maxLines: 3, enabledEntities: []), action: nil, requestLayout: interaction.requestLayout))
            }
        }

    }
    var result: [(AnyHashable, [PeerInfoScreenItem])] = []
    for section in InfoSection.allCases {''')
    component = v2+'ProfileScreenComponent.swift'
    replace(root, component, 'import Foundation\n', 'import Foundation\nimport SettingsUI\nimport PeerInfoVisualMediaPaneNode\n')
    replace(root, component,
        "/// The club's night as the page's card colours read it:",
        '''private final class StudioProfileCollectibleRow: ProfileInfoRowCustomContent {
    private let grid = StudioGiftPreviewGrid(frame: .zero)
    var context: AccountContext?
    var presentationData: PresentationData?

    override init() {
        super.init()
        self.view.addSubview(self.grid)
    }

    override func measure(width: CGFloat, transition: ComponentTransition) -> CGFloat {
        guard let context = self.context, let presentationData = self.presentationData else { return 0.0 }
        let side: CGFloat = 16.0
        let tile = floor((width - side * 2.0 - 20.0) / 3.0)
        let height = self.grid.update(context: context, enabled: true, width: width,
            sideInset: side, columns: 3, tileWidth: tile,
            visibleBounds: CGRect(x: 0.0, y: 0.0, width: width, height: 300.0),
            presentationData: presentationData, glass: true, maxItems: 3)
        self.grid.frame = CGRect(x: 0.0, y: 6.0, width: width, height: height)
        return height + 6.0
    }

    override var accessibilityValue: String? { return "Local collectible artwork previews. Not owned. See Gifts for the full preview collection." }
}

/// The club's night as the page's card colours read it:''')
    replace(root, component,
        '        private var actionRowActions: [String: ProfileAction] = [:]\n',
        '        private let studioCollectibleRow = StudioProfileCollectibleRow()\n        private var actionRowActions: [String: ProfileAction] = [:]\n')
    replace(root, component,
        '            if self.avatarUpload?.mode == .custom {\n',
        '''            if self.snapshot?.isMyProfile == true, !self.isEditing, component.peerId == component.context.account.peerId, let appearance = studioProfileAppearance(accountKey: String(component.context.account.id.int64)) {
                let currentTitle = self.snapshot?.title ?? ""
                self.snapshot?.title = appearance.name.isEmpty ? currentTitle : appearance.name
                self.snapshot?.statusText = (self.snapshot?.statusText ?? "") + " · " + appearance.status
                self.snapshot?.look = .colorful(ProfileBackdropColors(center: ProfileRGB(studioDisplayColor(appearance.colors[0])), edge: ProfileRGB(studioDisplayColor(appearance.colors[1])), text: .white))
            }
            if self.avatarUpload?.mode == .custom {
''')
    replace(root, component,
        '                // Contents of rows that are gone are dropped.\n',
        '''                if !self.isEditing && !snapshot.isMediaOnly {
                    var studioRows: [ProfileInfoCardView.Row] = []
                    if snapshot.isMyProfile, component.peerId == component.context.account.peerId {
                        if let appearance = studioProfileAppearance(accountKey: String(component.context.account.id.int64)) {
                            if !appearance.collectibleNames.isEmpty {
                                self.studioCollectibleRow.context = component.context
                                self.studioCollectibleRow.presentationData = component.presentationData
                                studioRows.append(ProfileInfoCardView.Row(id: "studioCollection", label: "", value: NSAttributedString(), accessibilityLabel: "Local collection, not owned", custom: self.studioCollectibleRow))
                            }
                        }

                    }
                    if !studioRows.isEmpty {
                        stackSections.append(ProfileSectionStackView.Section(id: "studioAppearance", header: nil, rows: studioRows, footer: nil))
                    }
                }
                // Contents of rows that are gone are dropped.
''')


def apply_collectible_previews(root):
    """Render a separately labeled, passive preview section inside the existing Gifts pane."""
    base = 'submodules/TelegramUI/Components/PeerInfo/'
    pane = base+'PeerInfoVisualMediaPaneNode/Sources/'
    shutil.copyfile(BASE / 'overlay/StudioGiftPreviewGrid.swift', root / pane / 'StudioGiftPreviewGrid.swift')
    listing = pane+'GiftsListView.swift'
    replace(root, listing,
        '    private var starsProducts: [ProfileGiftsContext.State.StarGift]?\n',
        '    private let studioPreviewGrid = StudioGiftPreviewGrid(frame: .zero)\n    private var starsProducts: [ProfileGiftsContext.State.StarGift]?\n')
    replace(root, listing,
        '        let starsOptionSize = CGSize(width: optionWidth, height: defaultOptionWidth)\n',
        '''        let starsOptionSize = CGSize(width: optionWidth, height: defaultOptionWidth)
        // The native owned-gift array and reference map are never changed.
        let previewHeight = self.studioPreviewGrid.update(
            context: self.context,
            enabled: self.peerId == self.context.account.peerId && !self.canSelect && !self.isCollection && !self.isReordering && self.profileGifts.currentState?.filter == .All,
            width: params.size.width,
            sideInset: itemsSideInset,
            columns: defaultItemsInRow,
            tileWidth: defaultOptionWidth,
            visibleBounds: visibleBounds.offsetBy(dx: 0.0, dy: -topInset),
            presentationData: params.presentationData,
            glass: self.tintsColors
        )
        if previewHeight > 0.0 {
            self.studioPreviewGrid.presentDetail = { [weak self] controller in
                self?.parentController?.present(controller, animated: true)
            }
            if self.studioPreviewGrid.superview == nil { self.addSubview(self.studioPreviewGrid) }
            self.studioPreviewGrid.frame = CGRect(x: 0.0, y: topInset, width: params.size.width, height: previewHeight)
        } else {
            self.studioPreviewGrid.removeFromSuperview()
        }
        let topInset = topInset + previewHeight
''')
    data = base+'PeerInfoData/Sources/PeerInfoData.swift'
    replace(root, data,
        '''                    if availablePanes != nil, profileGiftsContext != nil, let cachedData = peerView.cachedData as? CachedUserData {
                        if let starGiftsCount = cachedData.starGiftsCount, starGiftsCount > 0 {
                            availablePanes?.insert(.gifts, at: 1)
                        }
                    }''',
        '''                    if availablePanes != nil, profileGiftsContext != nil {
                        let starGiftsCount = (peerView.cachedData as? CachedUserData)?.starGiftsCount ?? 0
                        let hasPreviews = peerView.peerId == context.account.peerId && studioHasLocalCollectiblePreviews(accountKey: String(context.account.id.int64))
                        if starGiftsCount > 0 || hasPreviews {
                            availablePanes?.insert(.gifts, at: 1)
                        }
                    }''')

def apply_appearance_settings_entry(root):
    """Add an explicitly labeled local customization row to native Appearance settings."""
    relative = 'submodules/SettingsUI/Sources/Themes/ThemeSettingsController.swift'
    replace(root, relative, '    let openNameColorSettings: () -> Void\n',
        '    let openNameColorSettings: () -> Void\n    let openLocalAppearance: () -> Void\n')
    replace(root, relative, '        openNameColorSettings: @escaping () -> Void,\n',
        '        openNameColorSettings: @escaping () -> Void,\n        openLocalAppearance: @escaping () -> Void,\n')
    replace(root, relative, '        self.openNameColorSettings = openNameColorSettings\n',
        '        self.openNameColorSettings = openNameColorSettings\n        self.openLocalAppearance = openLocalAppearance\n')
    replace(root, relative, '    case showNextMediaOnTapInfo(PresentationTheme, String)\n',
        '    case showNextMediaOnTapInfo(PresentationTheme, String)\n    case localAppearance(PresentationTheme)\n')
    replace(root, relative, 'case .otherHeader, .sendWithCmdEnter, .showNextMediaOnTap, .showNextMediaOnTapInfo:',
        'case .otherHeader, .sendWithCmdEnter, .showNextMediaOnTap, .showNextMediaOnTapInfo, .localAppearance:')
    replace(root, relative, '        case .showNextMediaOnTapInfo:\n            return 18\n',
        '        case .showNextMediaOnTapInfo:\n            return 18\n        case .localAppearance:\n            return 19\n')
    replace(root, relative, '            case let .otherHeader(lhsTheme, lhsText):\n',
        '            case let .localAppearance(lhsTheme):\n                if case let .localAppearance(rhsTheme) = rhs { return lhsTheme === rhsTheme }\n                return false\n            case let .otherHeader(lhsTheme, lhsText):\n')
    replace(root, relative, '            case let .otherHeader(_, text):\n',
        '''            case .localAppearance:
                return ItemListDisclosureItem(presentationData: presentationData, systemStyle: .glass, title: "Local profile appearance", label: "", sectionId: self.section, style: .blocks, action: { arguments.openLocalAppearance() })
            case let .otherHeader(_, text):
''')
    replace(root, relative, '    entries.append(.showNextMediaOnTapInfo(presentationData.theme, strings.Appearance_ShowNextMediaOnTapInfo))\n',
        '    entries.append(.showNextMediaOnTapInfo(presentationData.theme, strings.Appearance_ShowNextMediaOnTapInfo))\n    entries.append(.localAppearance(presentationData.theme))\n')
    replace(root, relative, '    var pushControllerImpl: ((ViewController) -> Void)?\n',
        '    var pushControllerImpl: ((ViewController) -> Void)?\n    var presentStudioImpl: (() -> Void)?\n')
    replace(root, relative, '    }, selectAccentColor: { accentColor in\n',
        '    }, openLocalAppearance: { presentStudioImpl?()\n    }, selectAccentColor: { accentColor in\n')
    replace(root, relative, '    controller.alwaysSynchronous = true\n',
        '''    controller.alwaysSynchronous = true
    presentStudioImpl = { [weak controller] in
        Task { @MainActor in
            controller?.present(profileStudioController(accountKey: String(context.account.id.int64), lookupArtwork: { input, completion in
                studioLookupPublicArtwork(context: context, input: input, completion: completion)
            }, lookupProfile: { input, completion in
                studioLookupPublicProfile(context: context, input: input, completion: completion)
            }), animated: true)
        }
    }
''')

def apply(root):
    version = json.loads((root / 'versions.json').read_text())
    if version['app'] != '13.5' or version['xcode'] != '27.1':
        raise RuntimeError('Unexpected upstream version; review before applying the overlay.')
    shutil.copyfile(BASE / 'overlay/ProfileStudio.swift', root / 'submodules/SettingsUI/Sources/ProfileStudio.swift')
    shutil.copyfile(BASE / 'overlay/StudioProfileIntegration.swift', root / 'submodules/SettingsUI/Sources/StudioProfileIntegration.swift')
    replace(root, 'Telegram/BUILD', '    <key>CFBundleDisplayName</key>\n    <string>Telegram</string>\n    <key>CFBundleIdentifier</key>\n    <string>{telegram_bundle_id}</string>', '    <key>CFBundleDisplayName</key>\n    <string>StudioGram</string>\n    <key>CFBundleIdentifier</key>\n    <string>{telegram_bundle_id}</string>')
    icon = root / 'Telegram/Telegram-iOS/Telegram.icon'
    shutil.copyfile(BASE / 'overlay/StudioMark.svg', icon / 'Assets/Plane.svg')
    definition = json.loads((icon / 'icon.json').read_text())
    for group in definition['groups']:
        for layer in group['layers']:
            if layer.get('image-name') == 'Oval.svg':
                layer['fill-specializations'] = [{'value': {'linear-gradient': ['srgb:0.21,0.12,0.43,1.0','srgb:0.06,0.08,0.19,1.0']}}, {'appearance':'dark','value':{'automatic-gradient':'srgb:0.28,0.18,0.60,1.0'}}]
    (icon / 'icon.json').write_text(json.dumps(definition, indent=2)+'\n')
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
    apply_live_profile(root)
    apply_collectible_previews(root)
    apply_appearance_settings_entry(root)
    print('StudioGram overlay applied successfully.')

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('source', type=Path)
    apply(parser.parse_args().source.resolve())
