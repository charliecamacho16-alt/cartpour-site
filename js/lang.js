// Site language. Loaded in <head> (not deferred) so a Spanish browser's first visit to the English page goes to /es/
// before it paints. The EN/ES link remembers the choice, so the redirect never fights it. Opening the app carries the
// page's language into the app, unless the app already has one picked.
document.documentElement.classList.add('js'); // the hero's cart waits for its script only when scripts run
(() => {
  const es = document.documentElement.lang.startsWith('es');
  const recipe = /^\/(es\/recetas|recipes)\//.test(location.pathname); // these pages keep their language and scroll natively
  let pick = null;
  try { pick = localStorage.getItem('siteLang'); } catch (e) {}
  // only on arrival from outside the site: with storage blocked the EN link can't save the choice, and it bounced back to /es/
  if (!recipe && !es && !pick && /^es/i.test(navigator.language) && !document.referrer.startsWith(location.origin)) { location.replace('/es/' + location.hash); return; }
  // Smooth scrolling (GSAP, used by js/hero.js) only with a mouse or trackpad: phones skip its download and about half a second
  // of script. Written as deferred tags from here (the head), so GSAP runs before hero.js exactly as plain tags would; loading
  // it later from hero.js broke Google "jump to text" links (_tests/keyboard.py).
  if (!recipe && matchMedia('(pointer: fine)').matches && !matchMedia('(prefers-reduced-motion: reduce)').matches)
    for (const f of ['gsap', 'ScrollTrigger', 'ScrollSmoother']) document.write(`<script src="/js/gsap/${f}.min.js" defer><\/script>`);
  document.addEventListener('click', e => {
    const a = e.target.closest('a');
    if (!a) return;
    try {
      if (a.classList.contains('lang')) localStorage.setItem('siteLang', a.hreflang);
      else if (a.pathname === '/app/' && !localStorage.getItem('barLang')) localStorage.setItem('barLang', es ? 'es' : 'en');
    } catch (x) {}
  });
})();
