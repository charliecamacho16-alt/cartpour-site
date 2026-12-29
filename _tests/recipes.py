"""The recipe pages against the app. Run: py -3.14 _tests/recipes.py  (after make-recipes.py)
Every drink but the brands' own recipes has a page in both languages that names its partner, every link and picture on them exists, every "add these" link
puts all of that drink's ingredients on the shelf, so the app says it is ready; then a few pages in the browser, phone and computer."""
import functools, html, http.server, json, pathlib, re, sys, threading
from playwright.sync_api import sync_playwright
SITE = pathlib.Path(__file__).resolve().parent.parent
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=str(SITE)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE, URL, bad = f'http://127.0.0.1:{srv.server_address[1]}', 'https://cartpour.com', []
def check(name, ok, detail=''):
    if not ok: bad.append(name); print('FAIL', name, str(detail)[:300])

pages = {'/' + p.parent.relative_to(SITE).as_posix() + '/': p.read_text(encoding='utf-8') for d in ('recipes', 'es/recetas') for p in (SITE / d).rglob('index.html')}
real = lambda u: (SITE / (u + 'index.html' if u.endswith('/') else u)[1:]).is_file()
gone, adds = set(), {}
for u, s in pages.items():
    refs = {html.unescape(x).split('#')[0].split('?')[0] for x in re.findall(r'(?:href|src|content)="(?:https://cartpour\.com)?(/[^"/][^"]*|/)"', s)}
    gone |= {(u, r) for r in refs if not real(r)}
    alt = dict(re.findall(r'hreflang="(en|es)" href="https://cartpour\.com([^"]+)"', s))
    other = alt['es' if u.startswith('/recipes') else 'en']
    check('its partner names it ' + u, other in pages and f'href="{URL}{u}"' in pages.get(other, ''), other)
    data = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', s).group(1))
    m = re.search(r'/app/#(add|z)=([^"]+)"', s)
    if m:
        adds[u.strip('/').split('/')[-1]] = (m[1], m[2])
        r = data['@graph'][0]; check('its recipe data is whole ' + u, all(r['recipeIngredient']) and all(x['text'] for x in r['recipeInstructions']) and r['name'] and r['image'], r)
    check('nothing undefined ' + u, not re.search(r'undefined|\[object|NaN', s))
check('links and pictures all exist', not gone, sorted(gone)[:5])
maps = re.findall(r'<loc>https://cartpour\.com([^<]+)</loc>', (SITE / 'sitemap-recipes.xml').read_text(encoding='utf-8'))
check('the sitemap lists each page once', sorted(maps) == sorted(pages), (len(maps), len(pages)))

with sync_playwright() as p:
    b = p.chromium.launch()
    g = b.new_context(service_workers='block', locale='en-US').new_page(); g.route('**/*', lambda r: r.continue_() if r.request.url.startswith((BASE, 'data:')) else r.abort())
    g.goto(BASE + '/app/')
    n, wrong = g.evaluate("""adds => { const brand = new Set(BGROUPS.flatMap(([, m]) => Object.keys(m))), all = [...DB, ...ZDB].filter(c => !brand.has(c.src)), out = [];
      [...DB].forEach(c => brand.has(c.src) && adds[slug(c.n)] && out.push(c.n + ' is a brand recipe'));
      for (const c of all) { const [w, l] = adds[slug(c.n)] || ['', '']; if (w !== (c.z ? 'z' : 'add')) { out.push(c.n + ' no link'); continue }
        const names = l.split(','), pool = c.z ? ZGR.flatMap(g => g[1].split(',')) : keys, got = new Set(pool.filter(k => names.includes(slug(k)))); if (got.size !== names.length) out.push(c.n + ' has a name the app does not know: ' + l);
        got.forEach(k => EXP[k] && got.add(EXP[k])); const left = c.i.map(x => x.k).filter(k => !got.has(k) && k !== 'water'); if (left.length) out.push(c.n + ' lacks ' + left) }
      return [all.length, out] }""", adds)
    check('every drink can be made from its link', not wrong and n * 2 + 2 == len(pages), (n, len(pages), wrong[:8]))
    for w, touch in ((360, True), (1280, False)):
        c = b.new_context(viewport={'width': w, 'height': 800}, has_touch=touch, is_mobile=touch, locale='es-US', service_workers='block'); g = c.new_page(); err = []
        g.route('**/*', lambda r: r.continue_() if r.request.url.startswith((BASE, 'data:')) else r.abort())
        g.on('pageerror', lambda e: err.append(str(e))); g.on('console', lambda m: err.append(m.text) if 'Content Security' in m.text else None)
        for u in ('/recipes/', '/es/recetas/', '/recipes/gimlet/', '/es/recetas/gimlet/', '/es/recetas/virgin-strawberry-daiquiri/', max(pages, key=len), '/es' + max((k for k in pages if k.startswith('/recipes')), key=len).replace('recipes', 'recetas')):
            g.goto(BASE + u); g.wait_for_timeout(120)
            check(f'{u} {w}px stays put and fits', g.evaluate('location.pathname') == u and g.evaluate('document.documentElement.scrollWidth') <= w, (g.url, g.evaluate('document.documentElement.scrollWidth')))
        g.goto(BASE + '/es/recetas/gimlet/'); g.click('.sheet .btn'); g.wait_for_selector('#toastt:not(:empty)', state='attached')
        check(f'the button fills the shelf in Spanish {w}px', g.evaluate("[...sel].sort().join()+document.documentElement.lang") == 'gin,lime juice,simple syrupes', g.evaluate("[...sel]"))
        check(f'no errors {w}px', not err, err)
    b.close()
print(len(pages), 'pages,', len(bad), 'failures'); sys.exit(bool(bad))
