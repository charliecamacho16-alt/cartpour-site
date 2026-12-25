"""The phone in How it works (css/site.css, js/hero.js). Run: py -3.14 _tests/story.py
The drawn phone used to shrink with the screen while its text kept its size: on small phones the drinks' names ran past
its edge, and even on computers the last drink never showed. Scrolls through the section at real phones' visible sizes
(without the browser's bars), on a tablet and on a computer: every name must fit, and every drink and recipe line must
stay fully in view for at least 30 px of scrolling. Left out: a 2016 iPhone SE (320x454), whose drawing has room for two
rows, so the drinks pass by in about 20 px."""
import functools, http.server, pathlib, sys, threading
from playwright.sync_api import sync_playwright

SITE = pathlib.Path(__file__).resolve().parent.parent
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=str(SITE)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f'http://127.0.0.1:{srv.server_address[1]}'
SIZES = [(360, 612), (375, 553), (390, 664), (412, 732), (667, 331), (744, 954), (1440, 900)]
JS = """() => {
  const story = document.getElementById('story'), phone = story.querySelector('.sphone'), all = [...story.querySelectorAll('.row, .rc li')];
  const px = all.map(() => 0), cut = new Set(), text = document.createRange();
  const top = scrollY + story.getBoundingClientRect().top - 64, len = story.offsetHeight - (innerHeight - 64);
  const end = getComputedStyle(phone).maskImage === 'none' ? 11 : 48; // the frame, or on phones the fade
  for (let y = 0; y <= len; y += 5) {
    scrollTo({ top: top + y, behavior: 'instant' }); dispatchEvent(new Event('resize')); // a resize draws at once: no frame to wait for
    const p = phone.getBoundingClientRect();
    all.forEach((e, i) => {
      if (!e.matches('.view.on .on')) return;
      const r = e.getBoundingClientRect(); text.selectNodeContents(e);
      if (text.getBoundingClientRect().right > Math.min(r.right, p.right - 11) + 1) cut.add(e.textContent);
      if (r.top >= p.top + 43 && r.bottom <= p.bottom - end + 1) px[i] += 5; // 43: below the notch
    });
  }
  return [[...cut], all.filter((e, i) => px[i] < 30).map(e => e.textContent)];
}"""

fails = []
def check(name, ok, detail=''):
    print(('ok   ' if ok else 'FAIL ') + name, '' if ok else detail)
    if not ok: fails.append(name)

with sync_playwright() as p:
    b = p.chromium.launch()
    for path in ('/', '/es/'):
        pg = b.new_context(reduced_motion='reduce').new_page(); pg.goto(BASE + path) # reduced motion: no smoothing to wait for
        for w, h in SIZES:
            pg.set_viewport_size({'width': w, 'height': h}); pg.wait_for_timeout(200)
            cut, missed = pg.evaluate(JS)
            check(f'{path} {w}x{h}: every name fits, and every line comes into view', not cut and not missed, f'cut off {cut}, not in view long enough {missed}')
    b.close()
srv.shutdown()
print('failed:', fails or 'none')
sys.exit(1 if fails else 0)
