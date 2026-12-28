#!/usr/bin/env python3
"""Create a custom bundle configuration and disposable build-only signing material.
The downloaded IPA is not device-trusted: Sideloadly must re-sign it with the user's account.
"""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import subprocess
import tempfile
import uuid


def openssl(*args, **kwargs):
    return subprocess.run(['openssl', *map(str, args)], check=True, **kwargs)


def configure(source: Path, out: Path, api_id: str, api_hash: str, bundle: str):
    if not api_id.isdecimal() or not (0 < int(api_id) < 2**31) or not re.fullmatch(r'[0-9a-fA-F]{32}', api_hash):
        raise ValueError('Set valid TELEGRAM_API_ID and TELEGRAM_API_HASH GitHub Actions secrets from my.telegram.org/apps.')
    if not re.fullmatch(r'[A-Za-z][A-Za-z0-9-]*(\.[A-Za-z0-9-]+){2,}', bundle) or bundle.lower().startswith(('ph.telegra.', 'org.telegram.')):
        raise ValueError('Use a distinct reverse-DNS bundle identifier, e.g. org.studiogram.ios.')
    # Telegram's own source tree already provides a public self-signed placeholder for unsigned CI packaging.
    # Never use personal Apple certificates or credentials here.
    original = source / 'build-system/fake-codesigning'
    template = json.loads((source / 'build-system/appstore-configuration.json').read_text())
    old_bundle, team = template['bundle_id'], template['team_id']
    config = dict(template, bundle_id=bundle, api_id=api_id, api_hash=api_hash,
                  is_internal_build='false', is_appstore_build='false', appstore_id='0',
                  app_specific_url_scheme='studiogram', premium_iap_product_id='', enable_siri=False, enable_icloud=False)
    out.mkdir(parents=True, exist_ok=True)
    sign = out / 'build-only-signing'
    profiles = sign / 'profiles'; certs = sign / 'certs'
    profiles.mkdir(parents=True, exist_ok=True); certs.mkdir(parents=True, exist_ok=True)
    for p in (original/'certs').iterdir():
        if p.is_file(): shutil.copyfile(p, certs/p.name)
    with tempfile.TemporaryDirectory() as temporary:
        tmp = Path(temporary)
        public_key, private_key = tmp/'placeholder-cert.pem', tmp/'placeholder-key.pem'
        openssl('x509', '-inform', 'DER', '-in', certs/'Public.cer', '-out', public_key)
        command = ['pkcs12', '-in', certs/'SelfSigned.p12', '-nocerts', '-nodes', '-passin', 'pass:', '-out', private_key]
        try: openssl(*command, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        except subprocess.CalledProcessError: openssl('pkcs12', '-legacy', *command[1:], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        private_key.chmod(0o600)
        now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
        for p in sorted((original/'profiles').glob('*.mobileprovision')):
            raw = openssl('smime', '-inform','DER','-verify','-noverify','-in',p, stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout
            profile = plistlib.loads(raw)
            def rename(value):
                if isinstance(value, str): return value.replace(old_bundle, bundle)
                if isinstance(value, list): return [rename(v) for v in value]
                if isinstance(value, dict): return {k: rename(v) for k,v in value.items()}
                return value
            profile = rename(profile)
            profile.pop('DER-Encoded-Profile', None)
            profile.update(Name='StudioGram BUILD ONLY '+p.stem, AppIDName='StudioGram BUILD ONLY',
                           CreationDate=now, ExpirationDate=now+dt.timedelta(days=7), TimeToLive=7,
                           UUID=str(uuid.uuid4()).upper(), DeveloperCertificates=[(certs/'Public.cer').read_bytes()])
            # Main app gets only the minimum entitlements its upstream BUILD will generate.
            if p.stem == 'Telegram':
                profile['Entitlements'] = {'application-identifier': f'{team}.{bundle}',
                    'aps-environment':'production', 'com.apple.developer.team-identifier':team,
                    'com.apple.security.application-groups':[f'group.{bundle}'],
                    'keychain-access-groups':[f'{team}.*'], 'get-task-allow':False}
            data = tmp/'profile.plist'; data.write_bytes(plistlib.dumps(profile))
            target = profiles/p.name
            openssl('smime','-sign','-binary','-nodetach','-outform','DER','-signer',public_key,'-inkey',private_key,'-in',data,'-out',target)
            verified = openssl('smime','-inform','DER','-verify','-noverify','-in',target, stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout
            assert plistlib.loads(verified)['Entitlements']['application-identifier'].startswith(f'{team}.{bundle}')
    path = out/'configuration.json'; path.write_text(json.dumps(config,indent=2)+'\n'); path.chmod(0o600)
    print('Prepared custom bundle configuration and temporary build-only profiles. No Apple account is required for CI.')

if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('source',type=Path); p.add_argument('output',type=Path); args=p.parse_args()
    configure(args.source.resolve(),args.output.resolve(),os.environ.get('TELEGRAM_API_ID',''),os.environ.get('TELEGRAM_API_HASH',''),os.environ.get('STUDIOGRAM_BUNDLE_ID','org.studiogram.ios'))
