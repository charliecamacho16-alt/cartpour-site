// How it works story: the counts for its six bottles, read from the CartPour app (November 2026). If the recipe book changes,
// re-read them in the app: set the shelf to these bottles in this order and copy "You can pour N" and the
// "N more drinks are one bottle away" count.
const STEPS = [ // bottle, ready, one bottle away
  ['vodka', 0, 12], ['club soda', 1, 19], ['lime juice', 3, 22], ['tequila', 5, 35], ['triple sec', 7, 48], ['orange juice', 10, 58],
];
// The words around the numbers, in the page's language (the Spanish ones are the app's own, read from it in Spanish).
const ES = document.documentElement.lang.startsWith('es');
const L = ES ? {
  pour: 'Puedes servir ', one: ' bebida esta noche.', many: ' bebidas esta noche.', none: 'Aún no hay nada listo para servir.',
  ask: '¿Qué tienes en tu barra?', tap: 'Toca las botellas que tienes.', away: n => `${n} bebidas más están a una botella.`,
} : {
  pour: 'You can pour ', one: ' drink tonight.', many: ' drinks tonight.', none: 'Nothing ready to pour yet.',
  ask: 'What’s on your shelf?', tap: 'Tap the bottles you own.', away: n => `${n} more are one bottle away.`,
};
// "You can pour N drinks tonight." and the line under it, as the app writes them; k = 0 means nothing is selected
const count = (hl, sub, k, ready, away) => {
  const b = document.createElement('b'); b.textContent = ready; b.className = 'pop';
  hl.replaceChildren(...(ready ? [L.pour, b, ready === 1 ? L.one : L.many] : [k ? L.none : L.ask]));
  sub.textContent = k ? L.away(away) : L.tap;
};

// Smooth scrolling (GSAP ScrollSmoother, self-hosted in js/gsap/), with the data-speed / data-lag parallax in the HTML.
// Created before any ScrollTrigger, as GSAP requires. GSAP is there only with a mouse or trackpad (js/lang.js writes its
// script tags); on phones, under reduced motion, or if it fails to load, the page scrolls natively, the story pins with
// CSS sticky, and in-page links jump as usual.
const SM = window.ScrollSmoother && !matchMedia('(prefers-reduced-motion: reduce)').matches
  ? (gsap.registerPlugin(ScrollTrigger, ScrollSmoother), ScrollSmoother.create({ smooth: 1.2, smoothTouch: 0.1, effects: true, normalizeScroll: true }))
  : null;
if (SM) {
  document.documentElement.classList.add('smooth');
  // the content sits in a fixed wrapper, so the browser's own #anchor jump can't move it: glide there instead
  const go = (hash, smooth) => SM.scrollTo(hash && document.querySelector(hash) ? hash : 0, smooth, 'top 80px');
  document.addEventListener('click', e => {
    const a = e.target.closest('a[href^="#"]');
    if (!a) return;
    e.preventDefault(); go(a.hash, true); history.replaceState(null, '', a.hash || location.pathname);
  });
  if (location.hash) addEventListener('load', () => go(location.hash, false));
  // native scrolls (find in page, scrollIntoView, a Google "jump to text" link) move the fixed wrapper itself, behind the
  // smoother's back: the page stayed offset for good, or the link went nowhere. Fold any such scroll back into the smoother
  // (_tests/keyboard.py). Tab is handled by the smoother itself.
  const wrap = document.getElementById('smooth-wrapper');
  wrap.addEventListener('scroll', () => { const y = wrap.scrollTop; if (!y) return; wrap.scrollTop = 0; SM.scrollTo(SM.scrollTop() + y, false); });
}
// Hero: the bar cart. A tap on a bottle selects it, the glasses whose drinks can be made fill, and the shelf between them counts.
// MAKES: for each glass, the bottles its drink needs (bit 0 = the first bottle on the shelf). NEAR: every other drink that needs
// exactly one bottle that isn't on this cart, as [cart bottles it needs, how many such drinks]. Both were read from the app's
// recipe book (December 2026); _tests/cart.py compares all 1,024 possible carts with the app, so run it when recipes change.
const MAKES = [13,536,108,896,522,525,44,800,96,292,262,40];
const NEAR = [[1,3],[2,5],[4,2],[6,1],[9,8],[12,1],[13,5],[16,2],[24,4],[28,2],[32,10],[34,1],[36,1],[40,2],[48,1],[65,1],[68,1],[72,1],[77,1],[96,4],[104,2],[108,1],[118,1],[128,7],[192,1],[258,1],[260,2],[262,3],[272,1],[276,1],[288,2],[384,3],[388,1],[512,1],[513,1],[514,1],[520,1],[521,1],[522,2],[524,1],[525,2],[528,2],[536,3],[540,2],[544,1],[552,1],[640,1],[644,1],[768,1],[769,1],[770,6],[774,1],[788,1],[800,2],[823,1],[896,1]];
const PLAY = [[0, 950], [2, 330], [3, 330], [5, 620], [6, 620], [8, 620]]; // the cart's own demo: bottle, pause before it in ms
(() => {
  const cart = document.getElementById('cart');
  if (!cart) return;
  const btls = [...cart.querySelectorAll('.btl')], glasses = [...cart.querySelectorAll('.gls li')];
  const n = cart.querySelector('.n'), a = cart.querySelector('.a');
  const missing = (m, s) => { let k = 0; for (let x = m & ~s; x; x &= x - 1) k++; return k; };
  let s = btls.reduce((x, b, i) => x | (b.getAttribute('aria-pressed') === 'true') << i, 0), timer = 0;
  const show = next => {
    btls.forEach((b, i) => { const on = next >> i & 1; b.setAttribute('aria-pressed', !!on); b.classList.toggle('new', !!(on && !(s >> i & 1))); });
    let ready = 0, away = NEAR.reduce((t, [m, k]) => t + (m & ~next ? 0 : k), 0);
    glasses.forEach((li, i) => {
      const k = missing(MAKES[i], next), was = li.classList.contains('on');
      if (!k) ready++; else if (k === 1) away++;
      li.classList.toggle('on', !k); li.classList.toggle('new', !k && !was);
    });
    s = next; count(n, a, next, ready, away);
  };
  cart.addEventListener('click', e => {
    const i = btls.indexOf(e.target.closest('.btl'));
    if (i < 0) return;
    clearTimeout(timer); n.parentNode.setAttribute('role', 'status'); // your own taps are read out, the demo's are not
    show(s ^ 1 << i);
  });
  // the header's button stays quiet while the big one is on screen, and takes over once that has scrolled away
  new IntersectionObserver(([e]) => document.querySelector('.top').classList.toggle('quiet', e.isIntersecting), { rootMargin: '-64px 0px 0px' }).observe(document.querySelector('.hero .ctas'));
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return; // the markup is the demo's last frame
  show(0);
  new IntersectionObserver(([e], o) => {
    if (!e.isIntersecting) return;
    o.disconnect(); cart.classList.add('live');
    const step = k => { if (k < PLAY.length) timer = setTimeout(() => { show(s | 1 << PLAY[k][0]); step(k + 1); }, PLAY[k][1]); };
    step(0);
  }, { threshold: .1 }).observe(cart);
})();

// How it works story: the section pins below the header while you scroll through it, and the scroll plays the phone.
// Step 1 selects the six bottles (with the counts above), step 2 slides in the drinks, step 3 reveals the Margarita recipe.
// The drinks and recipe are written in the HTML; this only shows them. Scrolling back plays it backwards.
(() => {
  const story = document.getElementById('story');
  if (!story) return;
  const q = s => [...story.querySelectorAll(s)], views = q('.view'), words = q('.sw'), fills = q('.rail b');
  const chips = q('.chips .chip'), rows = q('.row'), lis = q('.rc li'), hl = story.querySelector('.hl'), sub = story.querySelector('.sub');
  const HEAD = 64; // the sticky header's height: the stage pins just below it
  let shown = 0, raf = 0, last = -1;
  const render = () => {
    raf = 0;
    const r = story.getBoundingClientRect(), p = Math.min(1, Math.max(0, (HEAD - r.top) / (r.height - (innerHeight - HEAD))));
    const step = Math.min(2, Math.floor(p * 3)), t = Math.min(1, (p * 3 - step) / .8); // each step plays over 80% of its third, then holds
    fills.forEach((f, i) => f.style.transform = `scaleX(${Math.min(1, Math.max(0, p * 3 - i))})`);
    if (step !== shown) { shown = step; views.forEach((v, i) => v.classList.toggle('on', i === step)); words.forEach((w, i) => w.classList.toggle('on', i === step)); }
    if (step === 0) {
      const k = Math.round(t * STEPS.length);
      if (k !== last) { last = k; chips.forEach((c, i) => c.classList.toggle('on', i < k));
        const [, ready, away] = k ? STEPS[k - 1] : ['', 0, 0];
        count(hl, sub, k, ready, away); }
    } else last = -1;
    if (step === 1) rows.forEach((x, i) => x.classList.toggle('on', i < Math.ceil(t * rows.length)));
    if (step === 2) lis.forEach((x, i) => x.classList.toggle('on', i < Math.ceil(t * lis.length)));
  };
  // with smoothing, ScrollTrigger pins the stage (CSS sticky can't work inside the moving content) and calls render on
  // every smoothed frame; the scroll event alone would fire at the real position, ahead of what is on screen
  if (SM) ScrollTrigger.create({ trigger: story, start: `top ${HEAD}px`, end: 'bottom bottom', pin: story.querySelector('.stage'), pinSpacing: false, onUpdate: render, onRefresh: render });
  addEventListener('scroll', () => { if (!raf) raf = requestAnimationFrame(render); }, { passive: true });
  addEventListener('resize', render);
  // at the top the HTML is already step 1's first frame; drawing it anyway forced a ~190 ms layout on load. A # link or a
  // restored scroll position (reload, Back) draws it now. Not scrollY: reading it forces the same layout
  const nav = performance.getEntriesByType('navigation')[0];
  if (location.hash || (nav && nav.type !== 'navigate')) render();
})();

// Footer wordmark: hover is CSS; this lights the letters a finger slides across, and sweeps the word once on arrival.
(() => {
  const word = document.querySelector('footer .word');
  if (!word) return;
  const letters = [...word.children], timers = new Map();
  const light = s => { s.classList.add('on'); clearTimeout(timers.get(s)); timers.set(s, setTimeout(() => s.classList.remove('on'), 1100)); };
  word.addEventListener('pointermove', e => { if (e.pointerType === 'mouse') return; const el = document.elementFromPoint(e.clientX, e.clientY); if (letters.includes(el)) light(el); });
  word.addEventListener('pointerdown', e => { if (letters.includes(e.target)) light(e.target); });
  const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
  new IntersectionObserver(([e], o) => { if (!e.isIntersecting) return; o.disconnect(); letters.forEach((s, i) => setTimeout(() => light(s), calm ? 0 : i * 70)); }, { threshold: .6 }).observe(word);
})();
