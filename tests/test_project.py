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

    def test_customization_has_no_network_or_session_api(self):
        text=(ROOT/'overlay/ProfileStudio.swift').read_text()
        for forbidden in ('URLSession','http://','https://','MTProto','LarpSessionExporter','api/session/export','import TelegramCore','import AccountContext','SecItemCopyMatching'):
            self.assertNotIn(forbidden,text)
        self.assertIn('let status = "Custom"',text)
        self.assertIn('studiogram.profile.appearance.v1.', text)
        self.assertIn('defaults.removeObject(forKey: legacyKey)', text)
        self.assertIn('UserDefaults.standard.removeObject(forKey: legacyKey)', text)
        self.assertNotIn('let status = "Local"',text)
        self.assertIn('UserDefaults.standard',text)

    def test_profile_integration_targets_both_screens(self):
        script=(ROOT/'scripts/apply_overlay.py').read_text()
        for target in ('PeerInfoHeaderNode.swift','PeerInfoProfileItems.swift','ProfileScreenComponent.swift'):
            self.assertIn(target,script)
        self.assertIn('apply_live_profile(root)',script)
        self.assertIn('peer?.id == self.context.account.peerId',script)
        self.assertIn('component.peerId == component.context.account.peerId',script)
        self.assertIn('Artwork collection · not owned',script)

    def test_native_gifts_preview_is_passive_and_separated(self):
        script=(ROOT/'scripts/apply_overlay.py').read_text()
        grid=(ROOT/'overlay/StudioGiftPreviewGrid.swift').read_text()
        for required in ('GiftsListView.swift','PeerInfoData.swift','studioHasLocalCollectiblePreviews','!self.canSelect','!self.isReordering','!self.isCollection','self.profileGifts.currentState?.filter == .All'):
            self.assertIn(required,script)
        for required in ('subject: .preview(attributes:', 'case .originalInfo: return false','Artwork collection · not owned','isUserInteractionEnabled = false'):
            self.assertIn(required,grid)
        for forbidden in ('StarGiftReference','ProfileGiftsContext.State.StarGift','subject: .uniqueGift','transferGift','sendGift','resellPrice:', 'purchase'):
            if forbidden == 'purchase':
                self.assertNotIn('purchase(',grid)
            else:
                self.assertNotIn(forbidden,grid)
        self.assertNotIn('studioDetails',script)
        self.assertNotIn('case profileStudio',script)

    def test_reference_lookup_is_display_only(self):
        helper=(ROOT/'overlay/StudioProfileIntegration.swift').read_text()
        for required in ('getUniqueStarGift(slug:', 'resolvePeerByName(name:', 'gift.title', 'gift.number', 'case .originalInfo: return false', 'JSONEncoder().encode(artwork)'):
            self.assertIn(required,helper)
        for forbidden in ('URLSession','transferGift','updatePeer','purchase','sendGift','gift.reference','gift.owner','user.firstName','user.phone','user.username'):
            self.assertNotIn(forbidden,helper)

    def test_editor_compatibility_and_custom_colors(self):
        editor=(ROOT/'overlay/ProfileStudio.swift').read_text()
        for required in ('var username: String?','var phone: String?','PHPickerViewController','ColorPicker("Center color"','ColorPicker("Edge color"','lookupProfile','lookupArtwork'):
            self.assertIn(required,editor)
        self.assertNotIn('PhotosPickerItem',editor)

    def test_appearance_entry_is_explicit_and_profile_actions_removed(self):
        script=(ROOT/'scripts/apply_overlay.py').read_text()
        for required in ('ThemeSettingsController.swift','Custom profile appearance','apply_appearance_settings_entry(root)','presentDetail ='):
            self.assertIn(required,script)
        for forbidden in ('PrivacySettings*.swift','studioCopy','studioEdit','apply_hidden_settings_entry'):
            self.assertNotIn(forbidden,script)

    def test_profile_import_uses_public_cosmetic_data(self):
        helper=(ROOT/'overlay/StudioProfileIntegration.swift').read_text()
        for required in ('filter: [.unique, .displayed]', 'entry.savedToProfile', 'state.filteredGifts.prefix(50)', 'StudioPublicProfileLook(colors: colors, artworks: artwork)', 'peer.id != context.account.peerId'):
            self.assertIn(required,helper)
        for forbidden in ('entry.reference', 'entry.fromPeer', 'gift.owner', 'gift.slug', 'gift.id'):
            self.assertNotIn(forbidden,helper)

    def test_custom_indicator_keeps_real_status_and_detail_uses_animation(self):
        script=(ROOT/'scripts/apply_overlay.py').read_text()
        grid=(ROOT/'overlay/StudioGiftPreviewGrid.swift').read_text()
        self.assertIn('presentationData.strings.Presence_online +',script)
        self.assertIn('self.snapshot?.statusText ?? ""',script)
        self.assertNotIn('appearance.name + " · Preview"',script)
        self.assertIn('label.text = String(item.title.prefix(64))',grid)
        self.assertIn('Artwork collection · not owned',grid)
        self.assertIn('Artwork reference · not owned',grid)
        self.assertGreaterEqual(grid.count('allowAnimations: !UIAccessibility.isReduceMotionEnabled'),2)
        self.assertIn('animatedArt.update(',grid)
        self.assertIn('studiogram.profile.appearance.v1.', grid)
        self.assertIn('?? defaults.data(forKey: "studiogram.local.preview.v1." + accountKey)', grid)

    def test_gift_detail_has_no_private_type_in_public_api(self):
        grid=(ROOT/'overlay/StudioGiftPreviewGrid.swift').read_text()
        self.assertIn('let serial: String?',grid)
        self.assertIn('private final class StudioGiftDetailSheet',grid)
        self.assertIn('presentDetail?(StudioGiftDetailSheet(item:',grid)
        self.assertNotIn('public var onTap: ((StudioGiftPreview)',grid)
        self.assertNotIn('Owned by',grid)

if __name__=='__main__': unittest.main()
