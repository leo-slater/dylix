"""Portable regression checks for locale selection inputs and actual packaged resources."""
from collections import Counter
from html.parser import HTMLParser
import json
from pathlib import Path
import plistlib
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from build_localizations import install_localizations

HAN = re.compile(r'[\u3400-\u9fff]')
FORMAT = re.compile(r'%(?:\d+\$)?[-+ #0]*(?:\d+|\*)?(?:\.(?:\d+|\*))?(?:hh|ll|h|l|z|t|j|L)?[diouxXfFeEgGaAcsp@%]')
TOKEN = re.compile(r'\{[A-Za-z][A-Za-z0-9]*\}')


class Markup(HTMLParser):
    def __init__(self):
        super().__init__()
        self.structure = []
        self.ids = set()
        self.controls = []

    def handle_starttag(self, tag, attrs):
        self.structure.append(tag)
        a = dict(attrs)
        if 'id' in a:
            self.ids.add(a['id'])
        if tag in ('input', 'button', 'script', 'link'):
            self.controls.append((tag, tuple((k, a[k]) for k in ('id','value','name','src','href','pattern','type','maxlength') if k in a)))


class EnglishLocalization(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for target in ('App', 'Share', 'Activity'):
            install_localizations(target, self.root / target)

    def test_language_tables_and_format_arguments(self):
        for target in ('App','Share','Activity'):
            folder=self.root / target
            en=plistlib.loads((folder/'en.lproj/Dylix.strings').read_bytes())
            zh=plistlib.loads((folder/'zh-Hans.lproj/Dylix.strings').read_bytes())
            self.assertEqual(en.keys(),zh.keys())
            for key, english in en.items():
                self.assertEqual(zh[key],key)
                self.assertTrue(english.strip(),key)
                self.assertIsNone(HAN.search(english),key)
                self.assertEqual(FORMAT.findall(key),FORMAT.findall(english),key)
                self.assertEqual(Counter(TOKEN.findall(key)),Counter(TOKEN.findall(english)),key)
            self.assertGreater(len(en),10)

    def test_english_web_controls_and_syntax(self):
        path=self.root/'App'
        pages=[]
        for lang in ('en','zh-Hans'):
            folder=path/(lang+'.lproj')
            page=Markup()
            page.feed((folder/'index.html').read_text())
            pages.append(page)
            subprocess.run(['node','--check',str(folder/'remote.js')],check=True)
        self.assertEqual(pages[0].structure,pages[1].structure)
        self.assertEqual(pages[0].ids,pages[1].ids)
        self.assertEqual(pages[0].controls,pages[1].controls)
        self.assertNotRegex((path/'en.lproj/index.html').read_text(),HAN)
        js=(path/'en.lproj/remote.js').read_text()
        self.assertNotRegex(re.sub(r'/\*.*?\*/','',js,flags=re.S),HAN)
        for name in ('index.html','remote.js'):
            self.assertEqual((path/'zh-Hans.lproj'/name).read_bytes(),(ROOT/'Resources/RemoteWeb'/name).read_bytes())

    def test_help_ids_sections_links(self):
        app=self.root/'App'
        en=json.loads((app/'en.lproj/articles.json').read_text())
        zh=json.loads((app/'zh-Hans.lproj/articles.json').read_text())
        self.assertEqual(en.keys(),zh.keys())
        for key,a in en.items():
            self.assertEqual(a['symbol'],zh[key]['symbol'])
            self.assertEqual(len(a['sections']),len(zh[key]['sections']))
            self.assertIsNone(HAN.search(json.dumps(a,ensure_ascii=False)))
        for name in ('PATGuide.json',):
            guides=[json.loads((app/(loc+'.lproj')/name).read_text()) for loc in ('en','zh-Hans')]
            self.assertEqual(guides[0]['reviewed'],guides[1]['reviewed'])
            self.assertEqual(len(guides[0]['sections']),len(guides[1]['sections']))
            self.assertIsNone(HAN.search(json.dumps(guides[0],ensure_ascii=False)))
            for a,b in zip(guides[0]['sections'],guides[1]['sections']):
                self.assertEqual([x['url'] for x in a.get('links',[])],[x['url'] for x in b.get('links',[])])

    def test_privacy_and_common_actions(self):
        app=self.root/'App/en.lproj'
        values=plistlib.loads((app/'InfoPlist.strings').read_bytes())
        self.assertEqual(values.keys(),{'NSLocalNetworkUsageDescription','NSCameraUsageDescription'})
        actions=plistlib.loads((app/'Dylix.strings').read_bytes())
        for source,expected in [('设置','Settings'),('项目','Projects'),('拒绝','Deny'),('取消','Cancel'),('保存','Save')]:
            self.assertEqual(actions[source],expected)


if __name__ == '__main__':
    unittest.main()
