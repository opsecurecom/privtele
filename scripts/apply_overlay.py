#!/usr/bin/env python3
"""Apply auditable custom code to the exact Telegram 13.5 source snapshot."""
from pathlib import Path
import argparse, json, shutil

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
    # Both modules already depend on SettingsUI. No new networking or ownership API.
    for module in (peer, v2):
        shutil.copyfile(BASE / 'overlay/StudioProfileIntegration.swift', root / module / 'StudioProfileIntegration.swift')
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
    replace(root, legacy_header, '            titleStringText = title\n', '            titleStringText = studioAppearance.map { ($0.name.isEmpty ? title : $0.name) + " · Preview" } ?? title\n')
    replace(root, legacy_header, '                subtitleStringText = presentationData.strings.Presence_online\n', '                subtitleStringText = studioAppearance?.status ?? presentationData.strings.Presence_online\n')
    legacy_rows = peer+'PeerInfoProfileItems.swift'
    replace(root, legacy_rows, 'import Foundation\n', 'import Foundation\nimport SettingsUI\n')
    replace(root, legacy_rows,'    case peerInfo\n    case agentProviders\n','    case studioAppearance\n    case peerInfo\n    case agentProviders\n')
    replace(root, legacy_rows,
        '    var result: [(AnyHashable, [PeerInfoScreenItem])] = []\n    for section in InfoSection.allCases {',
        '''    if isMyProfile, data.peer?.id == context.account.peerId {
        let accountKey = String(context.account.id.int64)
        if let look = studioProfileAppearance(accountKey: accountKey) {
            items[.studioAppearance]!.append(PeerInfoScreenLabeledValueItem(id: "studioDetails", label: "LOCAL PREVIEW · not account data", text: look.details, textBehavior: .multiLine(maxLines: 12, enabledEntities: []), action: nil, requestLayout: interaction.requestLayout))
            for (index, gift) in look.collectibleNames.enumerated() {
                items[.studioAppearance]!.append(PeerInfoScreenLabeledValueItem(id: "studioGift_\\(index)", label: "Sample collectible · not owned", text: gift, action: nil, requestLayout: interaction.requestLayout))
            }
        }
        items[.studioAppearance]!.append(PeerInfoScreenDisclosureItem(id: "studioEdit", text: "Edit local appearance", icon: PresentationResourcesSettings.appearance, action: {
            Task { @MainActor in
                interaction.getController()?.present(profileStudioController(accountKey: accountKey, onChange: { interaction.requestLayout(false) }), animated: true)
            }
        }))
    } else if let peer = data.peer, case let .user(user) = peer, user.botInfo == nil, peer.id != context.account.peerId, !peer.isFake, !peer.isScam {
        items[.studioAppearance]!.append(PeerInfoScreenDisclosureItem(id: "studioCopy", text: "Copy appearance as preview", icon: PresentationResourcesSettings.appearance, action: {
            studioCopyPublicProfile(context: context, peer: peer, giftsContext: data.profileGiftsContext, present: { controller in
                interaction.getController()?.present(controller, animated: true)
            })
        }))
    }
    var result: [(AnyHashable, [PeerInfoScreenItem])] = []
    for section in InfoSection.allCases {''')
    # The newer profile screen renders the local theme and title in its actual header, plus labeled in-page rows.
    component = v2+'ProfileScreenComponent.swift'
    replace(root, component, 'import Foundation\n', 'import Foundation\nimport SettingsUI\n')
    replace(root, component,
        '            if self.avatarUpload?.mode == .custom {\n',
        '''            if self.snapshot?.isMyProfile == true, !self.isEditing, component.peerId == component.context.account.peerId, let appearance = studioProfileAppearance(accountKey: String(component.context.account.id.int64)) {
                let currentTitle = self.snapshot?.title ?? ""
                self.snapshot?.title = (appearance.name.isEmpty ? currentTitle : appearance.name) + " · Preview"
                self.snapshot?.statusText = appearance.status
                self.snapshot?.look = .colorful(ProfileBackdropColors(center: ProfileRGB(studioDisplayColor(appearance.colors[0])), edge: ProfileRGB(studioDisplayColor(appearance.colors[1])), text: .white))
            }
            if self.avatarUpload?.mode == .custom {
''')
    replace(root, component,
        '                if let action = self.actionRowActions[id] {\n                    self.controller?.actionRouter.perform(action, source: .row(id, view))\n',
        '''                if id == "studioEdit", let component = self.component, component.peerId == component.context.account.peerId {
                    Task { @MainActor [weak self] in
                        self?.controller?.present(profileStudioController(accountKey: String(component.context.account.id.int64), onChange: { [weak self] in self?.controller?.relayoutPage() }), animated: true)
                    }
                } else if id == "studioCopy", let component = self.component, let peer = component.data?.peer {
                    studioCopyPublicProfile(context: component.context, peer: peer, giftsContext: component.data?.profileGiftsContext, present: { [weak self] controller in
                        self?.controller?.present(controller, animated: true)
                    })
                } else if let action = self.actionRowActions[id] {
                    self.controller?.actionRouter.perform(action, source: .row(id, view))
''')
    replace(root, component,
        '                // Contents of rows that are gone are dropped.\n',
        '''                if !self.isEditing && !snapshot.isMediaOnly {
                    var studioRows: [ProfileInfoCardView.Row] = []
                    let colors = ProfileInfoCardView.textSentinels
                    if snapshot.isMyProfile, component.peerId == component.context.account.peerId {
                        if let appearance = studioProfileAppearance(accountKey: String(component.context.account.id.int64)) {
                            studioRows.append(ProfileInfoCardView.Row(id: "studioDetails", label: "LOCAL PREVIEW · not account data", value: NSAttributedString(string: appearance.details, attributes: ProfileInfoCardView.valueAttributes(color: colors.value)), accessibilityLabel: "Local preview, " + appearance.details))
                            for (index, gift) in appearance.collectibleNames.enumerated() {
                                studioRows.append(ProfileInfoCardView.Row(id: "studioGift_\\(index)", label: "Sample collectible · not owned", value: NSAttributedString(string: gift, attributes: ProfileInfoCardView.valueAttributes(color: colors.value)), accessibilityLabel: "Sample collectible, " + gift))
                            }
                        }
                        studioRows.append(ProfileInfoCardView.Row(id: "studioEdit", label: "", value: NSAttributedString(string: "Edit local appearance", attributes: ProfileInfoCardView.valueAttributes(color: colors.accentAction)), isAction: true, hasTap: true, accessibilityLabel: "Edit local appearance"))
                    } else if let peer = component.data?.peer, case let .user(user) = peer, user.botInfo == nil, peer.id != component.context.account.peerId, !peer.isFake, !peer.isScam {
                        studioRows.append(ProfileInfoCardView.Row(id: "studioCopy", label: "", value: NSAttributedString(string: "Copy appearance as preview", attributes: ProfileInfoCardView.valueAttributes(color: colors.accentAction)), isAction: true, hasTap: true, accessibilityLabel: "Copy appearance as preview"))
                    }
                    if !studioRows.isEmpty {
                        stackSections.insert(ProfileSectionStackView.Section(id: "studioAppearance", header: nil, rows: studioRows, footer: nil), at: 0)
                    }
                }
                // Contents of rows that are gone are dropped.
''')

def apply(root):
    version = json.loads((root / 'versions.json').read_text())
    if version['app'] != '13.5' or version['xcode'] != '27.1':
        raise RuntimeError('Unexpected upstream version; review before applying the overlay.')
    peer = 'submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/'
    v2 = 'submodules/TelegramUI/Components/PeerInfo/ProfileScreen/Sources/Settings/'
    replace(root, peer+'PeerInfoScreen.swift', '    case appearance\n    case language\n', '    case appearance\n    case profileStudio\n    case language\n')
    replace(root, peer+'PeerInfoSettingsItems.swift', '        interaction.openSettings(.appearance)\n    }))', '        interaction.openSettings(.appearance)\n    }))\n    items[.advanced]!.append(PeerInfoScreenDisclosureItem(id: 8731, text: "Profile Studio", icon: PresentationResourcesSettings.appearance, action: {\n        interaction.openSettings(.profileStudio)\n    }))')
    replace(root, peer+'PeerInfoScreenSettingsActions.swift', '        case .appearance:\n            push(themeSettingsController(context: self.context))', '        case .appearance:\n            push(themeSettingsController(context: self.context))\n        case .profileStudio:\n            Task { @MainActor [weak self] in\n                guard let self else { return }\n                self.controller?.present(profileStudioController(accountKey: String(self.context.account.id.int64)), animated: true)\n            }')
    replace(root, v2+'SettingsActions.swift', '    case appearance\n    case language\n', '    case appearance\n    case profileStudio\n    case language\n')
    replace(root, v2+'SettingsActions.swift', '        case .appearance:\n            self.trimPush(themeSettingsController(context: context))','        case .appearance:\n            self.trimPush(themeSettingsController(context: context))\n        case .profileStudio:\n            Task { @MainActor [weak self] in\n                guard let self else { return }\n                self.present(profileStudioController(accountKey: String(self.context.account.id.int64)), animated: true)\n            }')
    replace(root, v2+'SettingsRowViews.swift','                    cardRows.append(disclosure("appearance", icon: PresentationResourcesSettings.appearance, title: strings.Settings_Appearance, destination: .appearance))','                    cardRows.append(disclosure("appearance", icon: PresentationResourcesSettings.appearance, title: strings.Settings_Appearance, destination: .appearance))\n                    cardRows.append(disclosure("profileStudio", icon: PresentationResourcesSettings.appearance, title: "Profile Studio", destination: .profileStudio))')
    shutil.copyfile(BASE / 'overlay/ProfileStudio.swift', root / 'submodules/SettingsUI/Sources/ProfileStudio.swift')
    # Distinct primary icon and name; leave existing Telegram assets as upstream dependencies.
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
        import re
        updated = re.sub(r'"CFBundleDisplayName"\s*=\s*"[^"]*";', '"CFBundleDisplayName" = "StudioGram";', data)
        if data != updated: path.write_text(updated, encoding='utf-8')
    # Sideloading can omit app-group entitlements. Main app only: retain application sandbox
    # and secure private keychain instead of weakening keychain accessibility or app-lock checks.
    passcode = 'submodules/PasscodeCore/Sources/Passcode.swift'
    replace(root, passcode, '    public let keychainScope: String?\n\n    public init(appGroupIdentifier: String, processRole: ProcessRole, biometricKeychainService: String? = nil, keychainScope: String? = nil) {','    public let keychainScope: String?\n    public let usePrivateStorage: Bool\n\n    public init(appGroupIdentifier: String, processRole: ProcessRole, biometricKeychainService: String? = nil, keychainScope: String? = nil, usePrivateStorage: Bool = false) {')
    replace(root, passcode, '        self.keychainScope = keychainScope\n', '        self.keychainScope = keychainScope\n        self.usePrivateStorage = usePrivateStorage\n')
    replace(root, passcode, '    public func sharedAccessGroup() throws -> String {\n        self.mutex.lock()\n        defer { self.mutex.unlock() }\n        guard let configuration = self.configuration else { throw PasscodeError.unavailable }\n        return configuration.appGroupIdentifier\n    }', '    public func sharedAccessGroup() throws -> String {\n        self.mutex.lock()\n        guard let configuration = self.configuration else {\n            self.mutex.unlock()\n            throw PasscodeError.unavailable\n        }\n        self.mutex.unlock()\n        if configuration.processRole == .mainApp && configuration.usePrivateStorage {\n            return try self.privateAccessGroup()\n        }\n        return configuration.appGroupIdentifier\n    }')
    app = 'submodules/TelegramUI/Sources/AppDelegate.swift'
    replace(root, app, '        try! PasscodeEnvironment.shared.configure(PasscodeConfiguration(appGroupIdentifier: appGroupName, processRole: .mainApp, biometricKeychainService: walletBiometricKeychainService), privateAccessGroup: {\n            BuildConfig.keychainAccessGroup(baseAppBundleId: baseAppBundleId)\n        })\n        let maybeAppGroupUrl = FileManager.default.containerURL(forSecurityApplicationGroupIdentifier: appGroupName)', '        let sharedContainer = FileManager.default.containerURL(forSecurityApplicationGroupIdentifier: appGroupName)\n        let maybeAppGroupUrl = sharedContainer ?? (try? FileManager.default.url(for: .applicationSupportDirectory, in: .userDomainMask, appropriateFor: nil, create: true))\n        try! PasscodeEnvironment.shared.configure(PasscodeConfiguration(appGroupIdentifier: appGroupName, processRole: .mainApp, biometricKeychainService: walletBiometricKeychainService, usePrivateStorage: sharedContainer == nil), privateAccessGroup: {\n            BuildConfig.keychainAccessGroup(baseAppBundleId: baseAppBundleId)\n        })')
    # Disable optional extensions to fit normal Personal Team signing limits. Main app stays native arm64.
    replace(root, 'build-system/Make/Make.py', '        if self.disable_provisioning_profiles:\n            combined_arguments += [\'--//Telegram:disableProvisioningProfiles\']', '        if self.disable_provisioning_profiles:\n            combined_arguments += [\'--//Telegram:disableProvisioningProfiles\']\n        if os.getenv("STUDIOGRAM_SIDELOAD_BUILD") == "1":\n            combined_arguments += ["--//Telegram:disableExtensions"]')
    apply_live_profile(root)
    print('StudioGram overlay applied successfully.')

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('source', type=Path)
    apply(parser.parse_args().source.resolve())
