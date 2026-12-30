import importlib.util
import pathlib
import plistlib
import struct
import tempfile
import unittest
import zipfile

ROOT=pathlib.Path(__file__).resolve().parents[1]

def load(name):
    spec=importlib.util.spec_from_file_location(name,ROOT/'scripts'/f'{name}.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module

verify=load('verify_ipa').verify

class ProjectTests(unittest.TestCase):
    def make_fixture(self, path, platform=2, bundle='org.studiogram.ios'):
        info={'CFBundleIdentifier':bundle,'CFBundleDisplayName':'StudioGram','CFBundleSupportedPlatforms':['iPhoneOS'],'CFBundleExecutable':'Telegram','CFBundleShortVersionString':'13.5'}
        command=struct.pack('<IIIIII',0x32,24,platform,0,0,0)
        header=struct.pack('<IIIIIIII',0xfeedfacf,0x100000c,0,2,1,len(command),0,0)
        with zipfile.ZipFile(path,'w') as z:
            z.writestr('Payload/StudioGram.app/Info.plist',plistlib.dumps(info))
            z.writestr('Payload/StudioGram.app/Telegram',header+command)

    def test_device_archive_accepted(self):
        with tempfile.TemporaryDirectory() as td:
            path=pathlib.Path(td)/'test.ipa';self.make_fixture(path);verify(path,'org.studiogram.ios');self.assertTrue(path.with_suffix('.sha256').exists())

    def test_simulator_archive_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            path=pathlib.Path(td)/'test.ipa';self.make_fixture(path,platform=7)
            with self.assertRaises(AssertionError): verify(path,'org.studiogram.ios')

    def test_wrong_bundle_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            path=pathlib.Path(td)/'test.ipa';self.make_fixture(path,bundle='ph.telegra.Telegraph')
            with self.assertRaises(AssertionError): verify(path,'org.studiogram.ios')

    def test_clean_native_source_and_single_settings_entry(self):
        script=(ROOT/'scripts/apply_overlay.py').read_text()
        self.assertIn('UserApperanceScreen.swift', script)
        self.assertIn('PeerNameColorProfilePreviewItem.swift', script)
        self.assertIn('GiftListItemComponent.swift', script)
        self.assertIn('UserAppearanceScreen(context: context, localPreview: true)', script)
        self.assertEqual(script.count('entries.append(.localProfilePreview(presentationData.theme))'), 1)
        self.assertIn('apply_live_profile(root)', script)
        self.assertNotIn('StudioGiftPreviewGrid', script)
        self.assertNotIn('StudioProfileIntegration', script)
        self.assertNotIn('ProfileStudio.swift', script)

    def test_local_draft_and_purchase_boundary(self):
        script=(ROOT/'scripts/apply_overlay.py').read_text()
        for symbol in ('LocalAppearancePreview: Codable', 'UserDefaults.standard', 'try self.localDraft(resolvedState).save(component.context)', 'guard self.component?.localPreview != true else { return }', 'guard self?.controller?.localAppearancePreview != true else { return }', 'if isPreview && controller.localAppearancePreview', 'if !component.localPreview, let gift = selectedGift'):
            self.assertIn(symbol, script)
        # The local state has no server account mutations or entitlement override.
        model=script.split("LOCAL_MODEL = ", 1)[1].split('def apply_native_appearance', 1)[0]
        self.assertNotIn('updateNameColorAndEmoji', model)
        self.assertNotIn('setEmojiStatus', model)
        self.assertNotIn('starsContext', model)
        self.assertNotRegex(script, r'isPremium\s*=(?!=)')

    def test_gift_lookup_is_read_only(self):
        script=(ROOT/'scripts/apply_overlay.py').read_text()
        self.assertIn('getUniqueStarGift(slug: slug)', script)
        self.assertIn('Collectibles', script)
        self.assertIn('Decorative collectible, not owned', script)
        self.assertNotIn('StarGiftReference', script)
        self.assertNotIn('transferGift(', script)
        self.assertNotIn('sendGift(', script)


    def test_native_live_rendering_is_isolated(self):
        script=(ROOT/'scripts/apply_overlay.py').read_text()
        live=script.split('def apply_live_profile(root):', 1)[1]
        for symbol in ('PeerInfoHeaderNode.swift','PeerInfoData.swift','GiftsListView.swift'):
            self.assertIn(symbol, script)
        self.assertIn('self.peer = peer', live)
        self.assertIn('appearancePeer?.effectiveProfileColor', live)
        self.assertIn('peer?.id == self.context.account.peerId', live)
        self.assertIn('withUpdatedProfileColor', live)
        self.assertIn('withUpdatedProfileBackgroundEmojiId', live)
        self.assertIn('withUpdatedEmojiStatus', live)
        self.assertNotIn('withUpdatedFlags', live)
        self.assertIn('self.starsItems[itemId] = (nil, visibleItem)', live)
        self.assertIn('subject: .uniqueGift(gift, nil)', live)
        self.assertNotIn('markDecoration', live)
        self.assertNotIn('paintpalette.fill', live)
        self.assertNotIn('peer.isPremium || simulatedPremium', live)
        self.assertNotIn('id: "localPremium"', script)
        self.assertNotIn('outline: .orange', live)
        self.assertNotIn('systemOrange', live)
        self.assertNotIn('self.starsProducts.append', live)
        self.assertIn('hasArtwork', live)

    def test_public_appearance_import_and_shared_projection(self):
        module=load('apply_overlay')
        script=(ROOT/'scripts/apply_overlay.py').read_text()
        self.assertIn('resolvePeerByName(name: username, referrer: nil, ageLimit: 0)', script)
        self.assertIn('searchLocalPeers(query: username, scope: .privateChats)', script)
        self.assertIn('searchRemotePeers(query: username, scope: .privateChats)', script)
        self.assertIn('first(where: matchesUsername)', script)
        self.assertIn('$0.flags.contains(.isActive)', script)
        self.assertIn('ProfileGiftsContext(account: context.account, peerId: peer.id, limit: 36)', script)
        self.assertIn('state.gifts where entry.savedToProfile', script)
        self.assertIn('guard !self.publicImportPending', script)
        self.assertIn('peer.id == context.account.peerId, let draft = load(context)', script)
        self.assertIn('LocalAppearancePreview.updates(context)', script)
        self.assertEqual(len(module.CROSS_SCREEN_FILES), len(set(module.CROSS_SCREEN_FILES)))
        self.assertTrue(any('ProfileSnapshotAdapter' in f for f in module.CROSS_SCREEN_FILES))
        self.assertTrue(any('ChatMessageBubbleItemNode' in f for f in module.CROSS_SCREEN_FILES))
        self.assertIn('import Foundation\\nimport TelegramCore\\nimport SwiftSignalKit', script)
        self.assertNotIn('withUpdatedFlags', script)

    def test_complete_public_import_preserves_existing_artwork(self):
        script=(ROOT/'scripts/apply_overlay.py').read_text()
        for symbol in ('importedSourceUsername', 'importedPublicUsernames', 'importedCollectibleUsernames',
                       'activeAliases = peer.usernames.filter', '!$0.flags.contains(.isEditable)',
                       'seenUsernames.insert(alias.username.lowercased())',
                       'state.count != nil', 'if canLoadMore && nextOffset == nil',
                       'existingSlugs.insert(gift.slug.lowercased())', 'existingIds.insert(gift.id)',
                       'UIPasteboard.general.string'):
            self.assertIn(symbol, script)
        self.assertNotIn('self.previewGifts = importedGifts', script)
        self.assertNotIn('withUpdatedUsernames', script)
        self.assertNotIn('withUpdatedPhone', script)

    def test_demo_identity_is_profile_only(self):
        script=(ROOT/'scripts/apply_overlay.py').read_text()
        project=load('apply_overlay')
        model=script.split('/// Presentation-only value.', 1)[1].split('private static let appearanceDidChange', 1)[0]
        self.assertNotIn('demoDisplayName', model)
        self.assertNotIn('demoPhone', model)
        self.assertNotIn('demoAliases', model)
        self.assertNotIn('premium', model)
        patch=script.split('def apply_marked_self_profile(root):', 1)[1].split('def apply(root):', 1)[0]
        for symbol in (
            'showDemo: Bool = false',
            'showDemo && isMyProfile && peer.id == context.account.peerId',
            'showDemo: !self.isEditing',
            'self.isMyProfile, !self.isSettings, let localAppearance',
            'ProfileRowInteraction(tap: .none, menu: [])',
            'isMyProfile && user.id == context.account.peerId',
            'text: phone, textColor: .accent, action: nil',
        ):
            self.assertIn(symbol, patch)
        self.assertNotIn('"Demo · "', patch)
        self.assertEqual(patch.count('"Demo profile · "'), 2)
        self.assertIn('let title = demo?.demoDisplayName ?? actualTitle', patch)
        self.assertIn('demoUsername: self.demoUsernameText', script)
        self.assertIn('self.demoNameText = peer.compactDisplayTitle', script)
        self.assertIn('self.demoUsernameText = publicUsernames.first', script)
        self.assertTrue(callable(project.apply_marked_self_profile))

    def test_public_reference_navigation_and_avatar_are_read_only(self):
        script=(ROOT/'scripts/apply_overlay.py').read_text()
        self.assertIn('updatedRemotePeer(peer: reference)', script)
        self.assertIn('matchesUsername(refreshed) ? refreshed : peer', script)
        self.assertIn('https://fragment.com/username/', script)
        self.assertIn('demo.demoAliases.contains(where:', script)
        self.assertIn('LocalAppearancePreview.fragmentUsernameURL(main)', script)
        self.assertIn('LocalAppearancePreview.fragmentUsernameURL(username)', script)
        self.assertIn('ProfileRowInteraction(tap: .perform(.openVerificationLink(url)), menu: [])', script)
        self.assertIn('context.sharedContext.openExternalUrl(context: context, urlContext: .generic, url: url', script)
        self.assertIn('self.core.updateDemoAvatar(context:', script)
        self.assertIn('enabled: self.snapshot?.isMyProfile == true && !self.isEditing', script)
        self.assertIn('self.demoAvatarPeer ?? page.headerPeer', script)
        self.assertIn('peer?.id == context.account.peerId', script)
        self.assertIn('self.demoAvatarLookupKey == key', script)
        self.assertIn('self.demoAvatarPeer != nil && !self.isEditing { return nil }', script)
        self.assertNotIn('Demo · Public reference', script)
        self.assertNotIn('importedReferencePeer', script)
        self.assertNotIn('withUpdatedPhoto(', script)
        self.assertNotIn('withUpdatedFlags', script)
        self.assertNotIn('withUpdatedUsernames', script)

    def test_simulated_balance_on_native_screens_is_nonspendable(self):
        script=(ROOT/'scripts/apply_overlay.py').read_text()
        project=load('apply_overlay')
        patch=script.split('def apply_demo_avatar_and_stars(root):', 1)[1].split('def apply(root):', 1)[0]
        self.assertIn('accountStars === component.starsContext', patch)
        self.assertIn('!component.starsContext.ton', patch)
        self.assertIn('simulatedCount: simulatedCount', patch)
        self.assertIn('component.simulatedCount ?? component.count', patch)
        self.assertIn('lhs.simulatedCount != rhs.simulatedCount', patch)
        self.assertIn('Simulated balance · not spendable', patch)
        self.assertIn('simulatedCount ?? self.starsState?.balance ?? StarsAmount.zero', patch)
        self.assertNotIn('simulatedBalanceFooter', patch)
        self.assertNotIn('simulatedBalanceHeight', patch)
        self.assertNotIn('starsContext.add(', patch)
        self.assertNotIn('count: self.starsState', patch)
        self.assertNotIn('updateBalance(', patch)
        self.assertTrue(callable(project.apply_demo_avatar_and_stars))

    def test_phone_regex_is_valid_swift_literal(self):
        script=(ROOT/'scripts/apply_overlay.py').read_text()
        self.assertIn('text.range(of: "^[+]?[0-9 ()-]*$"', script)

if __name__=='__main__': unittest.main()
