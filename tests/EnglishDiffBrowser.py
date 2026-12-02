"""Exercise both packaged diff viewers with real source lines and both presentation modes."""
from pathlib import Path
import os
import shutil
import sys
import tempfile
from playwright.sync_api import expect, sync_playwright

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'scripts'))
from build_localizations import install_localizations

with tempfile.TemporaryDirectory() as work, sync_playwright() as playwright:
    bundle = Path(work)
    shutil.copytree(root / 'Resources/GitDiff', bundle / 'GitDiff')
    shutil.copytree(root / 'Resources/Editor', bundle / 'Editor')
    install_localizations('App', bundle)
    browser = playwright.chromium.launch(executable_path=os.getenv('DYLIX_TEST_CHROMIUM'))
    for lang, filename in [('en', 'index.en.html'), ('zh-CN', 'index.html')]:
        en = lang == 'en'
        page = browser.new_page(viewport={'width': 390, 'height': 844})
        errors = []
        external = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.on('request', lambda req: external.append(req.url) if req.url.startswith(('https:', 'http:')) else None)
        page.goto((bundle / 'GitDiff' / filename).as_uri())
        expect(page.locator('html')).to_have_attribute('lang', lang)
        payload = {'patch': 'diff --git a/test.m b/test.m\n--- a/test.m\n+++ b/test.m\n@@ -1 +1 @@\n-旧值\n+保存\n', 'note': 'Unrelated note'}
        for kind, old, new in [('revision', 'Selected revision', 'Working tree'), ('staged', 'HEAD', 'Staging area'), ('restore', 'Current', 'After restore'), ('snapshot', 'Snapshot', 'Working tree')]:
            page.evaluate('data => window.renderDiff(data)', dict(payload, comparisonKind=kind))
            zh = {'Selected revision':'所选版本','Working tree':'当前工作区','HEAD':'HEAD','Staging area':'暂存区','Current':'当前内容','After restore':'恢复后','Snapshot':'存档'}
            expect(page.locator('#old-label')).to_have_text(old if en else zh[old])
            expect(page.locator('#new-label')).to_have_text(new if en else zh[new])
        expect(page.locator('#diff')).to_contain_text('保存')
        expect(page.locator('#diff')).to_contain_text('旧值')
        expect(page.locator('#split')).to_have_text('Split' if en else '对照')
        page.locator('#split').click()
        expect(page.locator('#split')).to_have_attribute('aria-pressed', 'true')
        page.locator('#wrap').click()
        expect(page.locator('#wrap')).to_have_attribute('aria-pressed', 'true')
        large = dict(payload, patch=payload['patch'].replace('+保存', '+' + 'x' * 20001))
        page.evaluate('data => window.renderDiff(data)', large)
        expect(page.locator('#stats')).to_have_text('Partial diff' if en else '部分差异')
        assert not errors, errors
        assert not external, external
        print(f'PASS {lang}: revision, staged, restore, snapshot, original source bytes, split, wrap, offline assets')
        page.close()
    browser.close()
