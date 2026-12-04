"""Native scrolling with smooth scrolling on (js/hero.js). Run: py -3.14 _tests/keyboard.py
ScrollSmoother moves the page inside a fixed wrapper. Anything that scrolls natively instead (find in page,
scrollIntoView, a Google "jump to text" link with #:~:text=) used to scroll that wrapper behind the smoother's back:
the page stayed offset for good, or a jump-to-text link went nowhere. Keyboard Tab is checked too; the smoother
handles that itself. The underscore keeps this folder off the published site (GitHub Pages runs Jekyll, which
skips _folders)."""
import functools, http.server, pathlib, sys, threading
from playwright.sync_api import sync_playwright

SITE = pathlib.Path(__file__).resolve().parent.parent
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=str(SITE)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f'http://127.0.0.1:{srv.server_address[1]}'

STATE = """() => ({ faq: document.querySelector('#faq summary').getBoundingClientRect().top,
  hero: document.querySelector('.hero').getBoundingClientRect().top,
  wrap: document.getElementById('smooth-wrapper').scrollTop, h: innerHeight })"""
ON_FAQ = "document.activeElement === document.querySelector('#faq summary')"

def tab(pg):
    for _ in range(80):
        pg.keyboard.press('Tab')
        if pg.evaluate(ON_FAQ): return

CASES = {  # how the FAQ is reached: (url suffix, action after load)
    'Tab key': ('', tab),
    'scrollIntoView (as find in page does)': ('', lambda pg: pg.evaluate("document.querySelector('#faq summary').scrollIntoView()")),
    'jump-to-text link': ('#:~:text=Who%20is%20it%20for', lambda pg: None),
}

fails = []
with sync_playwright() as p:
    b = p.chromium.launch()
    for path in ('/', '/es/'):
        for name, (suffix, act) in CASES.items():
            if path == '/es/' and suffix: suffix = '#:~:text=Para%20qui%C3%A9n%20es'
            pg = b.new_page(viewport={'width': 1280, 'height': 768})
            pg.on('pageerror', lambda e: fails.append(f'page error: {e}'))
            pg.goto(BASE + path + suffix); pg.wait_for_timeout(1500)
            if not pg.evaluate('!!window.ScrollSmoother && !!ScrollSmoother.get()'):
                fails.append(f'{path}: smooth scrolling did not start'); pg.close(); continue
            act(pg); pg.wait_for_timeout(1500); f = pg.evaluate(STATE)
            pg.evaluate('ScrollSmoother.get().scrollTo(0, false)'); pg.wait_for_timeout(1200); t = pg.evaluate(STATE)
            ok = f['wrap'] == 0 and f['faq'] < f['h'] and t['wrap'] == 0 and 0 <= t['hero'] < t['h'] / 2
            print(('ok   ' if ok else 'FAIL ') + f'{path} {name}: lands on the FAQ, and the top of the page is reachable again',
                  '' if ok else {'after': f, 'back at top': t})
            if not ok: fails.append(f'{path} {name}')
            pg.close()
    b.close()
srv.shutdown()
print('failed:', fails or 'none')
sys.exit(1 if fails else 0)
