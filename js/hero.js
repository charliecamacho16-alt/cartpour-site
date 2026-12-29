// The words around the numbers, in the page's language (the Spanish ones are the app's own, read from it in Spanish).
const ES = document.documentElement.lang.startsWith('es');
const L = ES ? {
  pour: 'Puedes servir ', one: ' bebida esta noche.', many: ' bebidas esta noche.', none: 'Aún no hay nada listo para servir.',
  ask: '¿Qué tienes en tu barra?', tap: 'Toca las botellas que tienes.', away: n => `${n} bebidas más están a una botella.`,
  open: n => n === 1 ? 'Abrir con esta botella' : `Abrir con estas ${n} botellas`,
} : {
  pour: 'You can pour ', one: ' drink tonight.', many: ' drinks tonight.', none: 'Nothing ready to pour yet.',
  ask: 'What’s on your shelf?', tap: 'Tap the bottles you own.', away: n => `${n} more are one bottle away.`,
  open: n => n === 1 ? 'Open with this bottle' : `Open with these ${n} bottles`,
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
// The page shows no brand's drink and no drink twice: the brands' own recipes and the same drink with another spirit (Vodka
// Gimlet, Kamikaze, Batanga) are left out of the glasses and of both counts, so for the same bottles the app says more than this page.
// MAKES: for each glass, the bottles its drink needs (bit 0 = the first bottle on the shelf). NEAR: every other drink that needs
// exactly one bottle that isn't on this cart, as [cart bottles it needs, how many such drinks]. Both were read from the app's
// recipe book (December 2026); _tests/cart.py compares all 1,024 possible carts with the app, so run it when recipes change.
const MAKES = [13,88,536,896,292,522,262,887];
const NEAR = [[1,1],[2,4],[4,1],[6,1],[9,2],[13,1],[16,2],[24,2],[28,2],[32,7],[34,1],[36,1],[40,2],[44,1],[48,1],[64,3],[128,7],[258,1],[260,2],[262,3],[272,1],[276,1],[288,1],[384,2],[388,1],[512,1],[514,1],[522,1],[525,1],[528,1],[536,2],[540,2],[544,1],[640,1],[644,1],[770,6],[774,1],[788,1],[800,1]];
const SHELF = ['tequila', 'gin', 'triple-sec', 'lime-juice', 'rum', 'vodka', 'cola', 'whiskey', 'lemon-juice', 'simple-syrup']; // the bottles, as the app's #add= link names them
const PLAY = [[0, 950], [2, 330], [3, 330], [1, 560], [8, 330], [9, 560], [4, 560], [7, 560]]; // the cart's own demo: bottle, pause before it in ms
const missing = (m, s) => { let k = 0; for (let x = m & ~s; x; x &= x - 1) k++; return k; };
// the bottles in s: how many drinks are ready, and how many more are one bottle away
const tally = s => MAKES.reduce(([r, a], m) => { const k = missing(m, s); return [r + !k, a + (k === 1)]; }, [0, NEAR.reduce((t, [m, k]) => t + (m & ~s ? 0 : k), 0)]);
(() => {
  const cart = document.getElementById('cart');
  if (!cart) return;
  const btls = [...cart.querySelectorAll('.btl')], glasses = [...cart.querySelectorAll('.gls li')];
  const n = cart.querySelector('.n'), a = cart.querySelector('.a'), open = cart.querySelector('.slab .btn');
  let s = btls.reduce((x, b, i) => x | (b.getAttribute('aria-pressed') === 'true') << i, 0), timer = 0;
  const show = next => {
    btls.forEach((b, i) => { const on = next >> i & 1; b.setAttribute('aria-pressed', !!on); b.classList.toggle('new', !!(on && !(s >> i & 1))); });
    glasses.forEach((li, i) => {
      const on = !missing(MAKES[i], next), was = li.classList.contains('on');
      li.classList.toggle('on', on); li.classList.toggle('new', on && !was);
    });
    s = next; count(n, a, next, ...tally(next));
    const have = SHELF.filter((_, i) => next >> i & 1); // what stands on the cart goes along to the app; an empty cart keeps the button's place
    open.style.visibility = have.length ? '' : 'hidden'; open.textContent = L.open(have.length); open.href = '/app/#add=' + have;
  };
  cart.addEventListener('click', e => {
    const i = btls.indexOf(e.target.closest('.btl'));
    if (i < 0) return;
    clearTimeout(timer); n.setAttribute('role', 'status'); a.setAttribute('role', 'status'); // your own taps are read out, the demo's are not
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
// Step 1 selects the cart demo's bottles (PLAY, with the same counts), step 2 slides in the drinks, step 3 reveals the Margarita recipe.
// The drinks and recipe are written in the HTML; this only shows them. Scrolling back plays it backwards.
(() => {
  const story = document.getElementById('story');
  if (!story) return;
  const q = s => [...story.querySelectorAll(s)], views = q('.view'), words = q('.sw'), fills = q('.rail b');
  const chips = q('.chips .chip'), rows = q('.row, .row ~ .lab'), lis = q('.rc li'), hl = story.querySelector('.hl'), sub = story.querySelector('.sub');
  const HEAD = 64; // the sticky header's height: the stage pins just below it
  let shown = 0, raf = 0, last = -1;
  const render = () => {
    raf = 0;
    const r = story.getBoundingClientRect(), p = Math.min(1, Math.max(0, (HEAD - r.top) / (r.height - (innerHeight - HEAD))));
    const step = Math.min(2, Math.floor(p * 3)), t = Math.min(1, (p * 3 - step) / .8); // each step plays over 80% of its third, then holds
    fills.forEach((f, i) => f.style.transform = `scaleX(${Math.min(1, Math.max(0, p * 3 - i))})`);
    if (step !== shown) { shown = step; views.forEach((v, i) => v.classList.toggle('on', i === step)); words.forEach((w, i) => w.classList.toggle('on', i === step)); }
    if (step === 0) {
      const k = Math.round(t * PLAY.length);
      if (k !== last) { last = k; chips.forEach((c, i) => c.classList.toggle('on', i < k));
        count(hl, sub, k, ...tally(PLAY.slice(0, k).reduce((x, [i]) => x | 1 << i, 0))); }
    } else last = -1;
    const v = views[step];
    if (step) v.scrollTop = t * v.scrollHeight - v.clientHeight; // once the lines shown fill the phone, it scrolls, as in the app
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
