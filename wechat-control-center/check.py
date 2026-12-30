import os
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
 b=p.chromium.launch(channel='chrome',args=['--no-proxy-server'])
 a=b.new_page(viewport={'width':1390,'height':900})
 m=b.new_page(viewport={'width':390,'height':1390},ignore_https_errors=True,is_mobile=True)
 for page in (a,m):page.on('pageerror',lambda e:print(str(e)[:100]))
 a.goto('http://127.0.0.1:8765/');a.wait_for_selector('.metric',timeout=6000)
 a.screenshot(path='data/desktop.png')
 a.click('[data-act=pair]');pin=a.inner_text('.code');a.click('[data-act=close]')
 m.goto('https://'+os.getenv('WC_HOST','127.0.0.1')+':8766/');m.fill('#pin',pin);m.click('[data-act=login]');m.wait_for_selector('.metric',timeout=5000)
 assert 'NaN' not in m.inner_text('body');m.screenshot(path='data/mobile.png')
 for page in (a,m):
  for j in range(6):
   page.click('[data-act=p'+str(j)+']',timeout=2500)
   print(j,page.inner_text('h1'),page.evaluate('document.body.scrollWidth-innerWidth'))
  page.click('[data-act=p2]');page.locator('tr[data-id]').first.click();assert page.locator('dialog').is_visible();page.click('[data-act=close]')
 m.on('dialog',lambda d:d.accept());m.click('[data-act=logout]');m.wait_for_selector('#pin',timeout=4000)
 b.close()
