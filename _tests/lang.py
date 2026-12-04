"""Language redirect (js/lang.js). Run: py -3.14 _tests/lang.py
A Spanish browser's first visit to the English page goes to /es/. With storage blocked (some cookie settings and
private modes) the EN link could not save the choice, so it bounced straight back to /es/ every time."""
import functools, http.server, pathlib, sys, threading
from playwright.sync_api import sync_playwright

SITE = pathlib.Path(__file__).resolve().parent.parent
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=str(SITE)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f'http://127.0.0.1:{srv.server_address[1]}'
BLOCK = "Object.defineProperty(window, 'localStorage', { get() { throw new DOMException('blocked', 'SecurityError') } })"

fails = []
def check(name, ok, detail=''):
    print(('ok   ' if ok else 'FAIL ') + name, '' if ok else detail)
    if not ok: fails.append(name)

with sync_playwright() as p:
    b = p.chromium.launch()
    es = b.new_context(locale='es-MX'); es.add_init_script(BLOCK); pg = es.new_page()
    pg.goto(BASE + '/'); pg.wait_for_timeout(800)
    check('a Spanish browser arriving at / goes to /es/', pg.url == BASE + '/es/', pg.url)
    pg.click('header a.lang'); pg.wait_for_timeout(1200)
    check('with storage blocked, EN stays on the English page', pg.url == BASE + '/', pg.url)
    en = b.new_context(locale='en-US'); pg = en.new_page(); pg.goto(BASE + '/'); pg.wait_for_timeout(800)
    check('an English browser stays on /', pg.url == BASE + '/', pg.url)
    b.close()
srv.shutdown()
print('failed:', fails or 'none')
sys.exit(1 if fails else 0)
