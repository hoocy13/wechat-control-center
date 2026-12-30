import os
from playwright.sync_api import sync_playwright
import subprocess
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='chrome',args=['--no-proxy-server'])
 errors=[]
 a=b.new_page(viewport={'width':1400,'height':900})
 m=b.new_page(viewport={'width':390,'height':844},is_mobile=True,ignore_https_errors=True)
 for p in [a,m]:
  p.set_default_timeout(4500)
  p.on('pageerror',lambda e:errors.append(str(e)))
 a.goto('http://127.0.0.1:8765/')
 a.click('[data-act=pair]');pin=a.inner_text('.code');a.click('[data-act=close]')
 m.goto('https://'+os.getenv('WC_HOST','127.0.0.1')+':8766/')
 m.fill('#pin',pin);m.click('[data-act=login]')
 for p in (m,a):
  p.click('[data-act=p7]');p.wait_for_selector('.panelhead')
  assert '微信已接收' in p.inner_text('article')
  if p==a:p.screenshot(path='data/notify.png')
  p.click('[data-act=p6]');p.wait_for_selector('.nodecard')
  print('cards',p.locator('.nodecard').count(),p.evaluate('document.body.scrollWidth-innerWidth'))
  if p==a:p.screenshot(path='data/fleet.png')
  p.click('[data-act^="choose:"]:not([data-act="choose:local"])');p.wait_for_selector('[data-act=qrlogin]')
  p.click('[data-act=p6]');p.click('[data-act="choose:local"]')
  p.wait_for_selector('.metric')
  print('switch back',p.inner_text('h1'))
 m.on('dialog',lambda t:t.accept());m.click('[data-act=logout]');m.wait_for_selector('#pin')
 t=b.new_page(ignore_https_errors=True)
 t.goto('https://127.0.0.1:18766/')
 t.set_default_timeout(5000)
 t.fill('#pin',subprocess.check_output(['docker','exec','wc-check-center-1','cat','/app/data/admin.code']).decode().strip())
 t.click('[data-act=login]');t.wait_for_selector('[data-act=register]');print('linux center',t.inner_text('h1'))
 assert not errors,errors
 b.close()
