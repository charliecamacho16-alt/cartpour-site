"""The landing page's numbers against the app's own recipe book. Run: py -3.14 _tests/cart.py
Clicks through all 1,024 possible carts on the English and the Spanish page, and compares the count, the "one bottle away"
line and the filled glasses with what the app at /app/ says for the same bottles. Then the Best next bottle card and the
How it works counts. If recipes changed, the numbers to fix are MAKES, NEAR and STEPS in js/hero.js and the card's HTML."""
import asyncio, functools, http.server, pathlib, sys, threading
from playwright.async_api import async_playwright

SITE = pathlib.Path(__file__).resolve().parent.parent
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
http.server.ThreadingHTTPServer.request_queue_size = 64
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=str(SITE)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f'http://127.0.0.1:{srv.server_address[1]}'

WALK = r"""() => { // one click per cart: in this order each cart differs from the one before by a single bottle
  const b = [...document.querySelectorAll('.btl')], num = s => +(document.querySelector(s).textContent.match(/\d+/) || [0])[0], out = {};
  b.forEach(x => x.getAttribute('aria-pressed') === 'true' && x.click());
  for (let k = 1; k < 1 << b.length; k++) { b[31 - Math.clz32(k & -k)].click();
    out[k ^ k >> 1] = [num('.slab .n'), num('.slab .a'), [...document.querySelectorAll('.gls .on a')].map(a => a.hash.slice(3)).sort().join(' ')]; }
  return out; }"""
CARD = """() => [...document.querySelectorAll('.buy li')].map(l => [l.querySelector('em').textContent.slice(2), parseInt(l.querySelector('strong').textContent), l.querySelector('small').textContent])"""
APP = """([names, lo, hi]) => { const out = {};
  for (let s = lo; s < hi; s++) { sel = new Set(names.filter((_, i) => s >> i & 1)); draw(); out[s] = [GREET[0], GREET[1], MAIN.filter(c => !miss(c).length).map(c => slug(c.n)).sort().join(' ')]; }
  return out; }"""
MORE = """([six, steps]) => { sel = new Set(six); draw(); const buys = BUYL.slice(0, 3).map(t => [t.k, t.n.length, t.n.slice(0, 3)]);
  return [buys, steps.map((_, i) => { sel = new Set(steps.slice(0, i + 1).map(x => x[0])); draw(); return [steps[i][0], ...GREET]; })]; }"""

fails = []
def check(name, ok, detail=''):
    print(('ok   ' if ok else 'FAIL ') + name, '' if ok else detail)
    if not ok: fails.append(name)

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        async def page(path, **o): # reduced motion: the cart doesn't play its own demo
            pg = await (await b.new_context(locale='en-US', reduced_motion='reduce', **o)).new_page()
            await pg.goto(BASE + path); await pg.wait_for_timeout(600); return pg
        en, es, *apps = await asyncio.gather(page('/'), page('/es/'), *(page('/app/') for _ in range(4)))
        names = await en.eval_on_selector_all('.btl', 'b => b.map(x => x.textContent)')
        six = await en.eval_on_selector_all('.btl[aria-pressed=true]', 'b => b.map(x => x.textContent)')
        steps, card = await en.evaluate('STEPS'), await en.evaluate(CARD)
        parts = await asyncio.gather(*(a.evaluate(APP, [names, max(1, i * 256), i * 256 + 256]) for i, a in enumerate(apps)))
        app = {k: v for d in parts for k, v in d.items()}
        for lang, pg in (('English', en), ('Spanish', es)):
            got = await pg.evaluate(WALK); bad = [k for k in app if got[k] != app[k]]
            check(f'{lang} page: all {len(app) + 1:,} carts match the app', len(app) == 1023 and not bad, [(k, got[k], app[k]) for k in bad[:3]])
        buys, count = await apps[0].evaluate(MORE, [six, steps])
        check('Best next bottle card matches the app', len(card) == 3 and all(c[0] == k and c[1] == n and c[2].startswith(', '.join(ex)) for c, (k, n, ex) in zip(card, buys)), (card, buys))
        check('How it works counts match the app', count == steps, (count, steps))
        await b.close()
asyncio.run(main())
srv.shutdown()
print('failed:', fails or 'none')
sys.exit(1 if fails else 0)
