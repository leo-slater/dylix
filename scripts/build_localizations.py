"""Install first-party localized resources before signing each target."""
import hashlib
import json
from pathlib import Path
import plistlib
import shutil

RESOURCES = Path(__file__).resolve().parents[1] / 'Resources'


def render_web(name, catalog):
    source = (RESOURCES / 'RemoteWeb' / name).read_bytes()
    descriptor = catalog['files'][name]
    if hashlib.sha256(source).hexdigest() != descriptor['sourceSha256']:
        raise ValueError(f'Review the new upstream {name} and refresh its localization map')
    output = bytearray()
    previous = 0
    for offset, key in descriptor['spans']:
        original = key.encode()
        if offset < previous or source[offset:offset + len(original)] != original:
            raise ValueError(f'Incorrect translation location in {name} at byte {offset}')
        output.extend(source[previous:offset])
        output.extend(catalog['translations'][key].encode())
        previous = offset + len(original)
    output.extend(source[previous:])
    return output


def install_localizations(target, bundle):
    source = RESOURCES / 'Localization'
    for directory in sorted((source / target).glob('*.lproj')):
        shutil.copytree(directory, bundle / directory.name, dirs_exist_ok=True)
    if target != 'App':
        return
    # Keep relative script, stylesheet and Editor paths in the original GitDiff directory.
    diff_dir = bundle / 'GitDiff'
    diff_dir.mkdir(exist_ok=True)
    diff_catalog = json.loads((source / 'GitDiff.json').read_text())
    for name, entries in diff_catalog.items():
        output = (RESOURCES / 'GitDiff' / name).read_text()
        for key, (count, english_text) in sorted(entries.items(), key=lambda item: -len(item[0])):
            if output.count(key) != count:
                raise ValueError(f'Review Git diff translation in {name}: {key}')
            output = output.replace(key, english_text)
        path = Path(name)
        (diff_dir / (path.stem + '.en' + path.suffix)).write_text(output)
    english = bundle / 'en.lproj'
    chinese = bundle / 'zh-Hans.lproj'
    for filename, original in [('articles.json', 'HelpArticles'), ('PATGuide.json', 'GitHelp')]:
        shutil.copyfile(RESOURCES / original / filename, chinese / filename)
    catalog = json.loads((source / 'RemoteWeb.json').read_text())
    for filename in catalog['files']:
        content = render_web(filename, catalog)
        if filename == 'remote.js':
            messages = json.loads((source / 'RemoteMessages.json').read_text())
            table = plistlib.loads((english / 'Dylix.strings').read_bytes())
            lookup = {message: table[message] for message in messages}
            marker = b'const remoteMessages = Object.freeze({});'
            if content.count(marker) != 1:
                raise ValueError('Review the remote service message lookup')
            js = json.dumps(lookup, ensure_ascii=True, separators=(',', ':')).encode('ascii')
            content = content.replace(marker, b'const remoteMessages = Object.freeze(' + js + b');')
        (english / filename).write_bytes(content)
        shutil.copyfile(RESOURCES / 'RemoteWeb' / filename, chinese / filename)
