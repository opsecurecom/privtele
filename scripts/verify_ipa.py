#!/usr/bin/env python3
"""Fail CI if the product is missing, malformed, compiled for the simulator, or misbranded."""
import plistlib, zipfile, struct, hashlib, sys
from pathlib import Path

def verify(path: Path, expected_bundle: str):
    with zipfile.ZipFile(path) as z:
        if z.testzip() is not None: raise ValueError('IPA archive CRC error')
        roots = [n for n in z.namelist() if n.startswith('Payload/') and n.endswith('.app/Info.plist') and n.count('/') == 2]
        if len(roots) != 1: raise ValueError('Expected exactly one app in Payload')
        info=plistlib.loads(z.read(roots[0])); prefix=roots[0][:-len('Info.plist')]
        assert info['CFBundleIdentifier']==expected_bundle, 'Unexpected bundle identifier'
        assert info.get('CFBundleDisplayName')=='StudioGram', 'Unexpected display name'
        assert 'iPhoneOS' in info.get('CFBundleSupportedPlatforms',[]), 'Not an iPhoneOS build'
        with z.open(prefix+info['CFBundleExecutable']) as binary:
            header=binary.read(32)
            assert header[:4] == b'\xcf\xfa\xed\xfe', 'Expected a thin Mach-O 64-bit executable'
            assert struct.unpack_from('<I',header,4)[0]==0x100000c, 'Expected arm64'
            num_commands = struct.unpack_from('<I',header,16)[0]
            commands = binary.read(struct.unpack_from('<I',header,20)[0]); offset=0; platform=None
            for _ in range(num_commands):
                kind,size=struct.unpack_from('<II',commands,offset)
                if kind==0x32: platform=struct.unpack_from('<I',commands,offset+8)[0]
                if size<8: raise ValueError('Invalid Mach-O load command')
                offset+=size
            assert platform==2, f'Expected iOS device platform, got {platform}'
        assert not any(n.startswith(prefix+'PlugIns/') and '.appex/' in n for n in z.namelist()), 'Unexpected app extensions'
        indicators = (b'LarpSessionExporter', b'LarpSessionImporter', b'larpgram-registry-v3.mirellemarket.workers.dev', b'api/session/export')
        for entry in z.infolist():
            if entry.is_dir() or not entry.filename.startswith(prefix): continue
            with z.open(entry) as stream:
                overlap = b''
                while chunk := stream.read(1024 * 1024):
                    data = overlap + chunk
                    if any(indicator in data for indicator in indicators):
                        raise ValueError(f'Unexpected LarpGram session export indicator in {entry.filename}')
                    overlap = data[-128:]
    with path.open('rb') as binary:
        digest = hashlib.file_digest(binary, 'sha256').hexdigest()
    path.with_suffix('.sha256').write_text(f'{digest}  {path.name}\n')
    print(f'Validated {path.name} — arm64 iPhoneOS, {info["CFBundleShortVersionString"]}, {path.stat().st_size/1024**2:.1f} MiB')

if __name__=='__main__': verify(Path(sys.argv[1]),sys.argv[2])
