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
    replace(root, legacy_header, '            titleStringText = title\n', '            titleStringText = studioAppearance.map { $0.name.isEmpty ? title : $0.name + " · Preview" } ?? title\n')
    replace(root, legacy_header, '                subtitleStringText = presentationData.strings.Presence_online\n', '                subtitleStringText = studioAppearance?.status ?? presentationData.strings.Presence_online\n')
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
                items[.studioAppearance]!.append(PeerInfoScreenLabeledValueItem(id: "studioCollection", label: "Collectible previews · not owned", text: names + (look.collectibleNames.count > 3 ? " …" : "") + " · See Gifts", textBehavior: .multiLine(maxLines: 3, enabledEntities: []), action: nil, requestLayout: interaction.requestLayout))
            }
        }
    } else if let peer = data.peer, case let .user(user) = peer, user.botInfo == nil, peer.id != context.account.peerId, !peer.isFake, !peer.isScam {
        items[.studioAppearance]!.append(PeerInfoScreenDisclosureItem(id: "studioCopy", text: "Use appearance", icon: PresentationResourcesSettings.appearance, action: {
            studioCopyPublicProfile(context: context, peer: peer, giftsContext: data.profileGiftsContext, present: { controller in
                interaction.getController()?.present(controller, animated: true)
            })
        }))
    }
    var result: [(AnyHashable, [PeerInfoScreenItem])] = []
    for section in InfoSection.allCases {''')
    component = v2+'ProfileScreenComponent.swift'
    replace
