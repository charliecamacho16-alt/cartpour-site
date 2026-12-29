# Writes a page for every drink in the app but the brands' own recipes (no brand's drink is shown on the website): /recipes/<name>/ and /es/recetas/<name>/, their A-Z lists, one picture each
# (img/drinks/, also the link preview) and sitemap-recipes.xml. Run it after update-app.py whenever a recipe changes:
#   py -3.14 make-recipes.py        needs Playwright, takes about half a minute
# Everything is read from app/index.html, so never edit the pages by hand. The look is css/recipe.css.
import base64, functools, http.server, json, re, shutil, threading
from html import escape as e
from pathlib import Path
from playwright.sync_api import sync_playwright

SITE = Path(__file__).resolve().parent
URL = 'https://cartpour.com'
T = {
 'en': dict(dir='recipes', home='/', open='Open', recipes='Recipes', ing='Ingredients', steps='Steps', add='Add these bottles to my bar', zadd='Add these to my shelf',
  more='One more bottle makes', zmore='One more ingredient makes', title='{} recipe – CartPour', desc='How to make {}: {}. Then see what else you can make with the bottles you own.', kind=('Cocktail', 'Mocktail'),
  all='All recipes', alltitle='All cocktail and mocktail recipes A–Z – CartPour', alldesc='{} cocktail and {} mocktail recipes, A to Z, with amounts in ounces and milliliters. Free.', c='Cocktails', z='Zero Proof',
  privacy='Privacy policy', terms='Terms of use', adult='For adults of legal drinking age. Please drink responsibly.', loc='en_US'),
 'es': dict(dir='es/recetas', home='/es/', open='Abrir', recipes='Recetas', ing='Ingredientes', steps='Pasos', add='Añadir estas botellas a mi barra', zadd='Añadir a mi estante',
  more='Con una botella más', zmore='Con un ingrediente más', title='Receta de {} – CartPour', desc='Cómo preparar {}: {}. Mira qué más puedes preparar con las botellas que tienes.', kind=('Cóctel', 'Mocktail'),
  all='Todas las recetas', alltitle='Todas las recetas de cócteles y mocktails de la A a la Z – CartPour', alldesc='{} recetas de cócteles y {} de mocktails, de la A a la Z, con medidas en onzas y mililitros. Gratis.', c='Cócteles', z='Sin Alcohol',
  privacy='Política de privacidad (en inglés)', terms='Términos de uso (en inglés)', adult='Para adultos con la edad legal para beber. Bebe con moderación.', loc='es_LA'),
}

# in the app's page: every drink as plain data, in the page's language, with the app's own functions
READ = r"""() => {
  const box = document.body.appendChild(document.createElement('div')), txt = h => { box.innerHTML = h; flush(); return box.textContent.trim() };
  const at = (t, u) => { UNIT = u; return amt(t) }, lead = /^[\d¼½¾⅓⅔⅛⅜⅝⅞.,\/ –-]+ ?ml\b/;
  const top = c => { const i = [...FAMOUS, ...FAMOUSZ].indexOf(c.n); return i < 0 ? (c.src === 'iba' ? 50 : c.src ? 99 : 70) : i };
  const brand = new Set(BGROUPS.flatMap(([, m]) => Object.keys(m))), ours = c => !brand.has(c.src);
  return [...DB, ...ZDB].filter(ours).map(c => {
    const buy = k => k !== 'water', k = [...new Set(c.i.map(x => x.k))].filter(buy), own = new Set([...k, ...k.map(x => EXP[x])]);
    // one bottle away from this drink's own bottles, sharing at least one with it: famous ones first, then the classics
    const next = (c.z ? ZDB : MAIN).filter(d => d !== c && ours(d)).map(d => [d, [...new Set(d.i.map(x => x.k))].filter(x => buy(x) && !own.has(x)), d.i.some(x => own.has(x.k))])
      .filter(([, m, hit]) => hit && m.length === 1).sort((a, b) => top(a[0]) - top(b[0]) || a[0].n.localeCompare(b[0].n)).slice(0, 6);
    return { slug: slug(c.n), name: c.dn || c.n, z: !!c.z, k: k.map(slug), keys: [...new Set(c.i.map(x => loc(x.k)))],
      i: c.i.map(x => { const o = at(x.t, 'oz'), m = at(x.t, 'ml'); return [o, o === m ? '' : (m.match(lead) || [''])[0]] }),
      st: c.st.split(';').map(s => s.trim()), fl: c.fl.map(f => loc(FK[f][1])), g: c.g.length ? txt(`<p>Garnish: ${c.g.map(gname).join(', ')}</p>`) : '',
      o: txt(origin(c)), s: SRC[c.src] ? txt(`<p>Source: ${SRC[c.src]}</p>`) : '', next: next.map(([d, m]) => [slug(d.n), d.dn || d.n, loc(m[0])]), pic: pic(c), glass: glass(c) } }) }"""
# one picture per drink, without words, so both languages share it
DRAW = r"""async n => { const c = [...DB, ...ZDB].find(c => slug(c.n) === n), v = document.createElement('canvas'), x = v.getContext('2d'); v.width = 1200; v.height = 630;
  const g = x.createLinearGradient(0, 0, 1200, 630); (c.z ? ['#d9f99d', '#ccfbf1', '#fef3c7'] : ['#fbcfe8', '#ddd6fe', '#cffafe']).forEach((k, i) => g.addColorStop(i / 2, k));
  x.fillStyle = g; x.fillRect(0, 0, 1200, 630); x.drawImage(await art(c), 330, 45, 540, 540); return v.toDataURL('image/jpeg', .72).split(',')[1] }"""

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=str(SITE)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
app = f'http://127.0.0.1:{srv.server_address[1]}/app/'
D, pics = {}, {}
with sync_playwright() as p:
    b = p.chromium.launch()
    for lang in T:
        g = b.new_context(locale=lang, service_workers='block').new_page()
        g.route('**/*', lambda r: r.continue_() if r.request.url.startswith((app, 'data:')) else r.abort())
        g.goto(app); D[lang] = g.evaluate(READ)
        if lang == 'en':
            defs = g.evaluate("[document.getElementById('lq').outerHTML,Object.fromEntries(Object.keys(ART).map(g=>[g,document.getElementById('cp-'+g).outerHTML]))]")
            for d in D['en']: pics[d['slug']] = base64.b64decode(g.evaluate(DRAW, d['slug']))
    b.close()
slugs = [d['slug'] for d in D['en']]
assert len(set(slugs)) == len(slugs) and slugs == [d['slug'] for d in D['es']], 'two drinks would share an address'

CSP = re.search(r'<meta http-equiv="Content-Security-Policy"[^>]*>', (SITE / 'index.html').read_text(encoding='utf-8')).group()
CP = '<span translate="no">CartPour</span>'
CSS = re.search(r'site\.css\?v=\d+', (SITE / 'index.html').read_text(encoding='utf-8')).group()

def page(lang, path, title, desc, img, main, data):
    t, other = T[lang], 'es' if lang == 'en' else 'en'
    at = {l: f'/{T[l]["dir"]}/{path}' for l in T}
    alt = ''.join(f'<link rel="alternate" hreflang="{h}" href="{URL}{at[l]}">\n' for h, l in (('en', 'en'), ('es', 'es'), ('x-default', 'en')))
    en = ' hreflang="en"' if lang == 'es' else ''
    return f'''<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
{CSP}
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{URL}{at[lang]}">
{alt}<script src="/js/lang.js"></script>
<link rel="icon" href="/favicon.ico" sizes="32x32">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<meta property="og:type" content="article">
<meta property="og:url" content="{URL}{at[lang]}">
<meta property="og:site_name" content="CartPour">
<meta property="og:locale" content="{t['loc']}">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:image" content="{URL}{img}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#f6f1ff" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#0a0618" media="(prefers-color-scheme: dark)">
<link rel="preload" href="/fonts/bricolage.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/fonts/figtree.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/css/{CSS}">
<link rel="stylesheet" href="/css/recipe.css?v=1">
<script type="application/ld+json">{json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('<', chr(92) + 'u003c')}</script>
</head>
<body>
<header class="top"><div class="wrap">
  <a class="brand" href="{t['home']}"><img src="/img/logo-64.png" alt="" width="32" height="32">{CP}</a>
  <a class="lang" href="{at[other]}" hreflang="{other}" lang="{other}" aria-label="{'ES, Español' if other == 'es' else 'EN, English'}">{other.upper()}</a>
  <a class="btn p" href="/app/">{t['open']} {CP}</a>
</div></header>
{main}
<footer class="foot"><a href="/{t['dir']}/">{t['all']}</a><a href="/privacy/"{en}>{t['privacy']}</a><a href="/terms/"{en}>{t['terms']}</a><span>{t['adult']}</span></footer>
<script data-goatcounter="https://cart-pour.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>
</body>
</html>
'''

def recipe(lang, d):
    t, z = T[lang], d['z']
    img, base = f"/img/drinks/{d['slug']}.jpg", f"/{t['dir']}/"
    title, desc = t['title'].format(d['name']), t['desc'].format(d['name'], ', '.join(d['keys']))
    svg = f'<svg width="0" height="0" style="position:absolute" aria-hidden="true">{defs[0]}{defs[1][d["glass"]]}</svg>'
    chips = ''.join(f'<li><a href="{base}{s}/"><span translate="no">{e(n)}</span> <small>+ {e(k)}</small></a></li>' for s, n, k in d['next'])
    main = f'''<main class="rx">{svg}
<nav class="crumb" aria-label="CartPour"><a href="{t['home']}">{CP}</a> › <a href="{base}">{t['recipes']}</a> › <span translate="no" aria-current="page">{e(d['name'])}</span></nav>
<article class="sheet">
{d['pic']}
<h1 translate="no">{e(d['name'])}</h1>
<p class="m">{e(' · '.join(d['fl']))}</p>
<h2>{t['ing']}</h2>
<ul class="ing">{''.join(f'<li><span>{e(o)}</span>' + (f'<small>{e(m)}</small>' if m else '') + '</li>' for o, m in d['i'])}</ul>
{f'<p class="m">{e(d["g"])}</p>' if d['g'] else ''}
<h2>{t['steps']}</h2>
<ol>{''.join(f'<li>{e(s)}</li>' for s in d['st'])}</ol>
<p class="m">{e(d['o'])}</p>
{f'<p class="m">{e(d["s"])}</p>' if d['s'] else ''}
<a class="btn p" href="/app/#{'z' if z else 'add'}={','.join(d['k'])}">{t['zadd' if z else 'add']}</a>
</article>
{f'<h2>{t["zmore" if z else "more"]}</h2><ul class="chips">{chips}</ul>' if chips else ''}
</main>'''
    crumbs = {'@type': 'BreadcrumbList', 'itemListElement': [{'@type': 'ListItem', 'position': i + 1, 'name': n, 'item': URL + u} for i, (n, u) in
        enumerate((('CartPour', t['home']), (t['recipes'], base), (d['name'], f"{base}{d['slug']}/")))]}
    data = {'@type': 'Recipe', 'name': d['name'], 'image': URL + img, 'description': desc, 'inLanguage': lang, 'recipeCategory': t['kind'][z], 'keywords': ', '.join(d['fl']),
        'recipeIngredient': [o for o, _ in d['i']], 'recipeInstructions': [{'@type': 'HowToStep', 'text': s} for s in d['st']]}
    if d['s']: data['creditText'] = d['s'] # someone else's recipe: named as the source, never as ours
    else: data['author'] = {'@type': 'Organization', 'name': 'CartPour', 'url': URL}
    return page(lang, d['slug'] + '/', title, desc, img, main, {'@context': 'https://schema.org', '@graph': [data, crumbs]})

def listing(lang):
    t, L = T[lang], D[lang]
    n = [sum(d['z'] == z for d in L) for z in (False, True)]
    plain = lambda s: s.translate(str.maketrans('áàâäãéèêëíìîïóòôöõúùûüñçÁÉÍÓÚÑ', 'aaaaaeeeeiiiiooooouuuuncAEIOUN')).lower()
    out = ''
    for z in (False, True):
        out += f'<h2 id="{"z" if z else "c"}">{t["z" if z else "c"]}</h2>'
        by = {}
        for d in sorted((d for d in L if d['z'] == z), key=lambda d: plain(d['name'])):
            a = plain(d['name']).lstrip('¿¡“"’(')[0].upper(); by.setdefault(a if a.isalpha() else '#', []).append(d)
        if not z: out += '<ul class="chips">' + ''.join(f'<li><a href="#{"n" if a == "#" else a}">{a}</a></li>' for a in by) + f'<li><a href="#z">{t["z"]}</a></li></ul>'
        for a, l in by.items():
            if not z: out += f'<h3 id="{"n" if a == "#" else a}">{a}</h3>'
            if not z or l is next(iter(by.values())): out += '<ul class="names">'
            out += ''.join(f'<li><a href="/{t["dir"]}/{d["slug"]}/" translate="no">{e(d["name"])}</a></li>' for d in l)
            if not z: out += '</ul>'
        if z: out += '</ul>'
    desc = t['alldesc'].format(*n)
    main = f'<main class="rx all"><nav class="crumb" aria-label="CartPour"><a href="{t["home"]}">{CP}</a> › <span aria-current="page">{t["recipes"]}</span></nav>\n<h1>{t["all"]}</h1><p class="m">{desc}</p>\n{out}\n</main>'
    return page(lang, '', t['alltitle'], desc, '/img/og-cart-es.jpg' if lang == 'es' else '/img/og-cart.jpg', main, {'@context': 'https://schema.org', '@type': 'CollectionPage', 'name': t['all'], 'inLanguage': lang})

# only now, with everything read and drawn, are the old pages replaced
for f in ('recipes', 'es/recetas', 'img/drinks'): shutil.rmtree(SITE / f, ignore_errors=True)
def put(path, s):
    f = SITE / path; f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(s if isinstance(s, bytes) else s.encode('utf-8'))
for s, j in pics.items(): put(f'img/drinks/{s}.jpg', j)
urls = []
for lang, t in T.items():
    put(f"{t['dir']}/index.html", listing(lang)); urls.append(f"{URL}/{t['dir']}/")
    for d in D[lang]: put(f"{t['dir']}/{d['slug']}/index.html", recipe(lang, d)); urls.append(f"{URL}/{t['dir']}/{d['slug']}/")
put('sitemap-recipes.xml', '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + ''.join(f'  <url><loc>{u}</loc></url>\n' for u in urls) + '</urlset>\n')
print(len(urls), 'pages;', len(pics), 'pictures,', sum(map(len, pics.values())) // 1024, 'KB')
