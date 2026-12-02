from pathlib import Path
import json,sys,os,tempfile
from playwright.sync_api import sync_playwright,expect
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'scripts'))
from build_localizations import install_localizations
scratch=tempfile.TemporaryDirectory()
stage=Path(scratch.name);install_localizations('App',stage)
chromium=os.environ.get('DYLIX_TEST_CHROMIUM')
with sync_playwright() as p:
 browser=p.chromium.launch(headless=True,executable_path=chromium)
 for loc in ('en','zh-Hans'):
  ctx=browser.new_context(viewport={'width':390,'height':844});page=ctx.new_page();errors=[];calls=[];paired=False
  def serve(route):
   global paired
   url=route.request.url.split('test.local')[-1].split('?')[0]
   if url.startswith('/api/'):
    calls.append(url)
    def send(obj,code=200):route.fulfill(status=code,content_type='application/json',body=json.dumps(obj))
    if url.endswith('/pair'):
     body=route.request.post_data_json
     if body['code']=='00000000':
      send({'error':{'message':'配对码无效或已过期'}},403)
     else:
      assert body['code']=='12345678' and body['name']=='Test Browser' and body['workspace']==False;paired=True;send({'data':{}})
    elif url.endswith('/status'):
     if not paired:send({'error':{'message':'Fixture'}},401)
     else:send({'session':{'csrf':'fixture','permission':'overview'},'data':{'sdk':['16.4'],'deviceName':'Test iPhone','system':'iOS','systemVersion':'15','version':'1.1.4','build':'284','defaultSDK':'16.4','minimumOS':'15.0','events':[]}})
    elif url.endswith('/events'):send({'data':[]})
    else:send({'data':{}})
    return
   if url=='/':dest=stage/(loc+'.lproj')/'index.html'
   elif url=='/remote.js':dest=stage/(loc+'.lproj')/'remote.js'
   elif url.startswith('/terminal/'):dest=(root/'Resources/Terminal')/url.split('/')[-1]
   else:dest=(root/'Resources/RemoteWeb')/url.lstrip('/')
   if dest.is_file():route.fulfill(path=str(dest))
   else:route.fulfill(status=404,body='')
  page.route('**/*',serve);page.on('pageerror',lambda e:errors.append(str(e)));page.goto('http://test.local/');expect(page.locator('#pair-form')).to_be_visible()
  expect(page.get_by_role('heading',name='Pair with Dylix' if loc=='en' else '与 Dylix 配对')).to_be_visible()
  page.locator('#device-name').fill('Test Browser');page.locator('#pair-code').fill('00000000');page.locator('#pair-submit').click()
  expect(page.locator('#pair-message')).to_contain_text('The pairing code is invalid or has expired.' if loc=='en' else '配对码无效或已过期')
  confirmation = {'summary':'导入项目','arguments':{'name':'导入项目','filename':'我的文件'}}
  displayed = json.loads(page.evaluate('c => confirmationText(c)', confirmation))
  assert displayed['summary'] == ('Import project' if loc == 'en' else confirmation['summary'])
  assert displayed['arguments'] == confirmation['arguments']
  page.locator('#pair-code').fill('12345678');page.locator('#pair-submit').click()
  expect(page.locator('#workspace')).to_be_visible()
  expect(page.locator('#device-title')).to_have_text('Test iPhone')
  nav=page.locator('.nav-button[data-id=settings]');nav.evaluate('(b)=>b.click()')
  expect(page.locator('#page-title')).to_have_text('Connection Settings' if loc=='en' else '连接设置')
  nav=page.locator('.nav-button[data-id=editor]');nav.evaluate('(b)=>b.click()')
  expect(page.locator('#module-body')).to_contain_text('This browser can only view' if loc=='en' else '此浏览器目前仅能查看')
  assert not errors,errors
  assert all(c in ['/api/v1/pair','/api/v1/events','/api/v1/status'] for c in calls),calls
  print('PASS',loc,'pair form, named fields, unmodified request, overview, navigation, restricted editor, no page errors')
  ctx.close()
 browser.close()
