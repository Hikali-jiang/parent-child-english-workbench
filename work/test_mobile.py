from playwright.sync_api import sync_playwright
import sys
url=sys.argv[1]
with sync_playwright() as p:
 b=p.chromium.launch(channel='chrome',headless=True)
 for width,ua in [(390,'iPhone MicroMessenger'),(320,'Android'),(430,'Android MicroMessenger')]:
  t=b.new_page(viewport=dict(width=width,height=844),user_agent=ua,is_mobile=True,has_touch=True,reduced_motion='reduce')
  errors=[]
  t.on('pageerror',lambda e:errors.append(str(e)))
  t.set_default_timeout(4000)
  t.goto(url,wait_until='networkidle')
  t.add_style_tag(content='*{scroll-behavior:auto!important;animation:none!important}')
  c=t.click; q=t.locator
  c('#homeHelp>summary')
  assert q('#wechatHelp').is_visible()==('MicroMessenger' in ua)
  assert q('#iosHelp p').is_visible()==('iPhone' in ua)
  assert t.evaluate('document.documentElement.scrollWidth<=innerWidth')
  if width==390:t.screenshot(path='work/check.png')
  c('#ages button:last-child');c('#quick button:first-child');c('#go');c('#star');c('#again')
  old=q('#cards .en').all_text_contents();assert len(old)==5
  t.reload();assert q('#ages button:last-child').get_attribute('aria-pressed')=='true'
  c('#ages button:first-child');c('#recentPane>summary');c('#recent button')
  assert old==q('#cards .en').all_text_contents()
  assert '3-6' in q('#rmeta').inner_text()
  c('#starPane>summary');c('#stars button');assert '0-1' in q('#rmeta').inner_text()
  c('#star');assert q('#stars button').count()==0
  c('#star');c('#recentPane>summary');t.once('dialog',lambda d:d.accept());c('#clearRecent')
  t.reload();assert q('#recent button').count()==0 and q('#stars button').count()==1
  c('#rail button:first-child');c('#go');t.reload();c('#recentPane>summary');c('#recent button');assert q('#cards .en').count()==5
  t.add_init_script("Object.defineProperty(window,'localStorage',{get(){throw Error('blocked')}})")
  t.reload();c('#go');assert q('#storageNote').is_visible() and q('#cards .en').count()==5
  assert not errors,errors
  print(width,'passed')
 b.close()
