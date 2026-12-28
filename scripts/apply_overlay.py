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
    print('StudioGram overlay applied successfully.')

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('source', type=Path)
    apply(parser.parse_args().source.resolve())
