"""Inspect a source-built device package, verify languages and embed the build evidence."""
import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import plistlib
import re
import shutil
import struct
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]
APP = 'Payload/TheosMobileCompiler.app'
HAN = re.compile(r'[\u3400-\u9fff]')


def macho(data):
    magic, cpu, _, kind, count, size, _, _ = struct.unpack_from('<8I', data)
    if (magic, cpu) != (0xFEEDFACF, 0x0100000C):
        raise ValueError('Expected a thin arm64 Mach-O')
    offset, libs, strings = 32, [], {}
    for _ in range(count):
        cmd, length = struct.unpack_from('<II', data, offset)
        if length < 8 or offset + length > 32 + size:
            raise ValueError('Invalid Mach-O load commands')
        if cmd & 0x7fffffff in (0xc, 0x18, 0x1f, 0x23):
            start = struct.unpack_from('<I', data, offset + 8)[0]
            libs.append(data[offset + start:offset + length].split(b'\0')[0].decode())
        if cmd == 0x19:
            sections = struct.unpack_from('<I', data, offset + 64)[0]
            for index in range(sections):
                pos = offset + 72 + 80 * index
                name = data[pos:pos+16].split(b'\0')[0].decode()
                if name not in ('__ustring', '__cstring'):
                    continue
                size_bytes, file_offset = struct.unpack_from('<QI', data, pos + 40)
                region = data[file_offset:file_offset+size_bytes]
                encoding = 'utf-16-le' if name == '__ustring' else 'utf-8'
                decoded = region.decode(encoding, errors='replace')
                strings[name] = sum(bool(HAN.search(s)) for s in decoded.split('\0'))
        offset += length
    if offset != 32 + size:
        raise ValueError('Mach-O load command area length mismatch')
    return {'arch': 'arm64', 'fileType': kind, 'dependencies': libs, 'stringsContainingHanBySection': strings}


def inspect(ipa, localized=True):
    with zipfile.ZipFile(ipa) as z:
        names = z.namelist()
        if len(names) != len(set(names)) or any(PurePosixPath(n).is_absolute() or '..' in PurePosixPath(n).parts for n in names):
            raise ValueError('Duplicate or invalid ZIP member')
        if z.testzip():
            raise ValueError('IPA ZIP checksum failed')
        def plist(path):
            return plistlib.loads(z.read(path))
        required = {'TheosMobileCompiler':APP, 'TweakForgeShare':APP+'/PlugIns/TweakForgeShare.appex',
                    'TweakForgeActivity':APP+'/PlugIns/TweakForgeActivity.appex'}
        app_info = plist(APP+'/Info.plist')
        report = {'sha256': hashlib.file_digest(open(ipa, 'rb'), 'sha256').hexdigest(), 'edition':app_info.get('DylixEdition'),
                  'version':app_info['CFBundleShortVersionString'], 'build':app_info['CFBundleVersion'], 'sdk':app_info['DTSDKName'],
                  'bundleExecutables':{}, 'ZIPMembers':len(names)}
        if any(n.endswith('embedded.mobileprovision') for n in names):
            raise ValueError('Provisioning profile present in unsigned distribution')
        for framework in ('libLLVM', 'lld', 'clang', 'ios_system', 'perl', 'TFTaskActivity'):
            required[framework]=APP+'/Frameworks/'+framework+'.framework'
        for label, folder in required.items():
            d=plist(folder+'/Info.plist')
            binname=folder+'/'+d['CFBundleExecutable']
            record=macho(z.read(binname))
            if not zipfile.Path(z,binname).is_file() or not (z.getinfo(binname).external_attr >> 16) & 0o111:
                raise ValueError('Executable mode missing: '+binname)
            record.update(bundleID=d['CFBundleIdentifier'], minimumOS=d.get('MinimumOSVersion'))
            report['bundleExecutables'][label]=record
            for lib in record['dependencies']:
                if lib.startswith('@rpath/') and APP+'/Frameworks/'+lib[7:] not in names and not lib.startswith('@rpath/libswift'):
                    raise ValueError('Unresolved bundled dependency: '+lib)
            if '.appex' in folder:
                if d['CFBundleVersion']!=app_info['CFBundleVersion'] or d['CFBundleShortVersionString']!=app_info['CFBundleShortVersionString']:
                    raise ValueError('Extension version mismatch')
                expected=('com.apple.share-services' if label=='TweakForgeShare' else 'com.apple.widgetkit-extension')
                if d['NSExtension']['NSExtensionPointIdentifier']!=expected:
                    raise ValueError('Extension point mismatch')
            if localized and label in ('TheosMobileCompiler','TweakForgeShare','TweakForgeActivity'):
                en=plist(folder+'/en.lproj/Dylix.strings')
                zh=plist(folder+'/zh-Hans.lproj/Dylix.strings')
                if not en or en.keys()!=zh.keys() or any(HAN.search(v) for v in en.values()):
                    raise ValueError('Localized bundle tables incomplete: '+folder)
                record['EnglishKeys']=len(en)
        if localized:
            for filename in ('InfoPlist.strings','articles.json','PATGuide.json','index.html','remote.js'):
                for lang in ('en','zh-Hans'):
                    z.getinfo(f'{APP}/{lang}.lproj/{filename}')
            for name in ('index.en.html', 'review.en.js'):
                content = z.read(f'{APP}/GitDiff/{name}').decode('utf-8')
                if HAN.search(content):
                    raise ValueError(f'Unreviewed Chinese text in English Git diff asset {name}')
                if name.endswith('.html') and 'review.en.js' not in content:
                    raise ValueError('English Git diff page must load its English script')
        sdk=plist(APP+'/SDKResource.plist')
        if hashlib.sha256(z.read(APP+'/SDK.zip')).hexdigest()!=sdk['sha256']:
            raise ValueError('Embedded SDK checksum mismatch')
        flex=json.loads(z.read(APP+'/FLEXPlugin/manifest.json'))
        for record in flex['files'].values():
            if hashlib.sha256(z.read(APP+'/FLEXPlugin/'+record['name'])).hexdigest()!=record['sha256']:
                raise ValueError('Bundled FLEX checksum mismatch')
        return report


if __name__ == '__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--stage',required=True,type=Path)
    p.add_argument('--output',required=True,type=Path)
    args=p.parse_args()
    info=plistlib.loads((args.stage/'Info.plist').read_bytes())
    version=info['CFBundleShortVersionString']
    build=info['CFBundleVersion']
    ipa=args.stage.parent.parent/f'Dylix-{version}-build{build}-opensource-unsigned.ipa'
    for bundle in [args.stage,*args.stage.glob('PlugIns/*.appex'),*args.stage.glob('Frameworks/*.framework')]:
        subprocess.run(['codesign','--verify','--strict',str(bundle)],check=True)
    report=inspect(ipa)
    args.output.mkdir(parents=True,exist_ok=True)
    name=f'Dylix-{version}-build{build}-English-unsigned.ipa'
    shutil.copy2(ipa,args.output/name)
    (args.output/'SHA256SUMS').write_text(report['sha256']+'  '+name+'\n')
    (args.output/'package-inspection.json').write_text(json.dumps(report,indent=2)+'\n')
