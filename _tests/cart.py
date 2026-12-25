"""The landing page's numbers against the app's own recipe book. Run: py -3.14 _tests/cart.py
Clicks through all 1,024 possible carts on the English and the Spanish page, and compares the count, the "one bottle away"
line and the filled glasses with what the app at /app/ says for the same bottles, without the drinks the page leaves out: the
brands' own recipes and TWINS (with those left in, the same count must give the app's own numbers). Then each page as it opens: the cart, the How it works phone, the Best next bottle card, and no
brand named anywhere. If recipes changed, the numbers to fix are MAKES and NEAR in js/hero.js and those parts' HTML."""
import asyncio, functools, http.server, pathlib, re, sys, threading, unicodedata
from playwright.async_api import async_playwright

SITE = pathlib.Path(__file__).resolve().parent.parent
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
http.server.ThreadingHTTPServer.request_queue_size = 64
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=str(SITE)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f'http://127.0.0.1:{srv.server_address[1]}'
TWINS = ['Vodka Gimlet', 'Kamikaze', 'Batanga'] # a Gimlet, a Margarita and a Cuba Libre with another spirit
SHELF = ['gin', 'rum', 'vodka', 'whiskey', 'dry vermouth', 'lime juice', 'lemon juice'] # the bottles in the card's sentence

WALK = r"""() => { // one click per cart: in this order each cart differs from the one before by a single bottle
  const b = [...document.querySelectorAll('.btl')], num = s => +(document.querySelector(s).textContent.match(/\d+/) || [0])[0], out = {};
  b.forEach(x => x.getAttribute('aria-pressed') === 'true' && x.click());
  for (let k = 1; k < 1 << b.length; k++) { b[31 - Math.clz32(k & -k)].click();
    out[k ^ k >> 1] = [num('.slab .n'), num('.slab .a'), [...document.querySelectorAll('.gls .on a')].map(a => a.hash.slice(3)).sort().join(' ')]; }
  return out; }"""
OPEN = r"""() => { // the page before anyone clicks
  const q = s => [...document.querySelectorAll(s)], t = e => e.textContent.trim(), num = s => +(document.querySelector(s).textContent.match(/\d+/) || [0])[0];
  const b = q('.btl'), rows = q('#story .row, #story .row ~ .lab'), k = rows.findIndex(e => e.matches('.lab'));
  return { names: b.map(t), pressed: b.reduce((s, x, i) => s | (x.getAttribute('aria-pressed') === 'true') << i, 0), demo: PLAY.reduce((s, [i]) => s | 1 << i, 0), slab: [num('.slab .n'), num('.slab .a')],
    order: PLAY.map(([i]) => t(b[i])), chips: q('#story .chip').slice(0, PLAY.length).map(t), count: +rows[0].closest('.view').querySelector('.hl b').textContent, ready: rows.slice(0, k).map(t), away: rows.slice(k + 1).map(t),
    shelf: t(document.querySelector('.buy').previousElementSibling), card: q('.buy li').map(l => [...l.querySelectorAll('em, strong, small')].map(t)), html: document.documentElement.outerHTML.replace(/<(script|style|svg)\b.*?<\/\1>/gs, ' ') }; }"""
BOOK = "const book = MAIN.filter(c => !BGROUPS.some(([, m]) => c.src in m) && !twins.includes(c.n)), put = b => { sel = new Set(b); draw(); };"
APP = "([twins, names, lo, hi]) => {" + BOOK + """ const out = {}, all = n => MAIN.filter(c => miss(c).length === n).length;
  for (let s = lo; s < hi; s++) { put(names.filter((_, i) => s >> i & 1)); const k = book.map(c => miss(c).length);
    if (all(0) !== GREET[0] || all(1) !== GREET[1]) throw Error(`cart ${s}: counted ${all(0)}/${all(1)}, the app says ${GREET}`);
    out[s] = [k.filter(x => !x).length, k.filter(x => x === 1).length, book.filter((_, i) => !k[i]).map(c => slug(c.n)).sort().join(' ')]; }
  return out; }"""
MORE = "([twins, cart, shelf]) => {" + BOOK + """ const es = LANG === 'es', ing = k => es ? kes(k) : k, name = c => c.dn || c.n, plain = new Set(book.map(name));
  const short = n => book.filter(c => miss(c).length === n).map(name).sort((a, b) => a.localeCompare(b));
  put(cart); const ready = short(0), away = short(1); put(shelf);
  return { ready, away, shelf: shelf.map(ing), brands: BGROUPS.flatMap(([, m]) => Object.values(m).map(b => b[0])), card: BUYL.slice(0, 3).map(({ k, n }) => { const some = n.filter(x => plain.has(x)).slice(0, 3), rest = n.length - some.length;
    return ['+ ' + ing(k), n.length + (es ? ' bebidas nuevas' : ' new drinks'), some.join(', ') + (rest ? es ? ` y ${rest} más` : ` and ${rest} more` : '')]; }) }; }"""

fails = []
def check(name, ok, detail=''):
    print(('ok   ' if ok else 'FAIL ') + name, '' if ok else detail)
    if not ok: fails.append(name)
flat = lambda s: unicodedata.normalize('NFD', s).encode('ascii', 'ignore').decode().lower() # Tito’s is titos, Patrón is patron

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        async def page(path, locale='en-US'): # reduced motion: the cart doesn't play its own demo
            pg = await (await b.new_context(locale=locale, reduced_motion='reduce')).new_page()
            await pg.goto(BASE + path); await pg.wait_for_timeout(600); return pg
        en, es, app_es, *apps = await asyncio.gather(page('/'), page('/es/'), page('/app/', 'es-MX'), *(page('/app/') for _ in range(4)))
        first = [await pg.evaluate(OPEN) for pg in (en, es)]; names = first[0]['names']
        parts = await asyncio.gather(*(a.evaluate(APP, [TWINS, names, max(1, i * 256), i * 256 + 256]) for i, a in enumerate(apps)))
        app = {k: v for d in parts for k, v in d.items()}
        for lang, pg, o, a in (('English', en, first[0], apps[0]), ('Spanish', es, first[1], app_es)):
            got = await pg.evaluate(WALK); bad = [k for k in app if got[k] != app[k]]
            check(f'{lang} page: all {len(app) + 1:,} carts match the app', len(app) == 1023 and not bad, [(k, got[k], app[k]) for k in bad[:3]])
            check(f'{lang} page: the cart opens as its demo ends', o['pressed'] == o['demo'] and o['slab'] == app[str(o['demo'])][:2], (o['pressed'], o['demo'], o['slab'], app[str(o['demo'])]))
            m = await a.evaluate(MORE, [TWINS, [n for i, n in enumerate(names) if o['demo'] >> i & 1], SHELF])
            check(f'{lang} page: the How it works phone shows the same cart and its drinks', o['chips'] == o['order'] and o['ready'] == m['ready'] and o['count'] == len(m['ready']) and o['away'] and set(o['away']) <= set(m['away']), (o['chips'], o['order'], o['ready'], m['ready'], o['count'], o['away']))
            check(f'{lang} page: the Best next bottle card matches the app', o['card'] == m['card'] and all(re.sub(r' juice$|^jugo de ', '', x) in o['shelf'] for x in m['shelf']), (o['card'], m['card'], o['shelf'], m['shelf']))
            named = [x for x in m['brands'] if re.search(rf'\b{re.escape(flat(x))}\b', flat(o['html']))]
            check(f'{lang} page: no brand is named', len(m['brands']) > 40 and not named, named)
        await b.close()
asyncio.run(main())
srv.shutdown()
print('failed:', fails or 'none')
sys.exit(1 if fails else 0)
