"""Run with Python Playwright and Chrome against a local HTTP preview URL."""
import sys
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b=p.chromium.launch(channel='chrome',headless=True)
    t=b.new_page(viewport={'width':390,'height':844},is_mobile=True,has_touch=True)
    errors=[]
    t.on('pageerror',lambda e:errors.append(str(e)))
    t.goto(sys.argv[1])
    t.click('#go')
    def play(i):
        t.locator('.say').nth(i).click()
        t.wait_for_function('activeAudio && !activeAudio.player.paused && activeAudio.player.currentTime>0')
        assert t.evaluate('activeAudio.player.getAttribute("src")===US_AUDIO[last.rows['+str(i)+'].en]')
    play(0)
    play(1)
    t.wait_for_function('activeAudio===null')
    t.click('#star')
    t.reload()
    t.click('#recentPane>summary')
    t.click('#recent button')
    play(2)
    t.click('#starPane>summary')
    t.click('#stars button')
    play(3)
    t.click('#again')
    play(4)
    t.locator('.say').nth(4).click()
    assert t.evaluate('activeAudio===null')
    t.evaluate("US_AUDIO[last.rows[0].en]='missing.mp3'")
    t.locator('.say').first.click()
    t.wait_for_function('document.getElementById("toast").textContent.includes("未能播放")')
    assert t.evaluate('activeAudio===null')
    assert not errors,errors
    print('play, switch, end, history, favorite, next, stop and unavailable passed')
    b.close()
