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
        self.assertIn('LOCAL PREVIEW',text)
        self.assertIn('UserDefaults.standard',text)

if __name__=='__main__': unittest.main()
