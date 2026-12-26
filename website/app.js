import { TRANSLATIONS, SCENARIOS, EXP_DETAILS } from './i18n.js';

const STORAGE_THEME_KEY = 'slatebi-color-scheme';
const STORAGE_LANG_KEY = 'slatebi-lang';

const state = {
  lang: document.documentElement.lang === 'en' ? 'en' : 'zh-CN',
  scenario: 'executive',
  expStep: 0,
  motionPaused: false,
  cycleTimer: null,
  typeTimer: null,
};

function getByPath(obj, path) {
  return path.split('.').reduce((acc, part) => (acc ? acc[part] : undefined), obj);
}

/* =========================
   Theme Management (Pure White Light Default)
   ========================= */
const colorSchemeMeta = document.querySelector('meta[name="color-scheme"]');
const themeToggleBtn = document.getElementById('theme-toggle');

function isDarkMode() {
  return colorSchemeMeta?.getAttribute('content') === 'dark';
}

function updateThemeButtonLabel() {
  if (!themeToggleBtn) return;
  const dict = TRANSLATIONS[state.lang].meta;
  const label = isDarkMode() ? dict.themeToLight : dict.themeToDark;
  themeToggleBtn.setAttribute('aria-label', label);
  themeToggleBtn.setAttribute('title', label);
}

function applyTheme(theme, persist = true) {
  const next = theme === 'dark' ? 'dark' : 'light';
  colorSchemeMeta?.setAttribute('content', next);
  if (persist) {
    try {
      localStorage.setItem(STORAGE_THEME_KEY, next);
    } catch {
      // Ignore storage failures
    }
  }
  updateThemeButtonLabel();
}

themeToggleBtn?.addEventListener('click', () => {
  applyTheme(isDarkMode() ? 'light' : 'dark', true);
});

window.addEventListener('storage', (event) => {
  if (event.key === STORAGE_THEME_KEY && (event.newValue === 'light' || event.newValue === 'dark')) {
    applyTheme(event.newValue, false);
  }
  if (event.key === STORAGE_LANG_KEY && (event.newValue === 'zh-CN' || event.newValue === 'en')) {
    applyLanguage(event.newValue, false);
  }
});

/* =========================
   3D Prism Showcase Tilt + Specular Glare
   ========================= */
const showcaseScene = document.getElementById('showcase-scene');
const showcaseTilt = document.getElementById('showcase-tilt');
const showcaseGlare = document.getElementById('showcase-glare');

if (showcaseScene && showcaseTilt && window.matchMedia('(pointer: fine)').matches) {
  showcaseScene.addEventListener('pointermove', (event) => {
    if (state.motionPaused || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    const rect = showcaseTilt.getBoundingClientRect();
    const relX = (event.clientX - rect.left) / rect.width;
    const relY = (event.clientY - rect.top) / rect.height;
    const rotateY = (relX - 0.5) * 7.5;
    const rotateX = (0.5 - relY) * 6.5;
    showcaseTilt.style.transform = `rotateX(${rotateX.toFixed(2)}deg) rotateY(${rotateY.toFixed(2)}deg)`;
    if (showcaseGlare) {
      showcaseGlare.style.setProperty('--gx', `${(relX * 100).toFixed(1)}%`);
      showcaseGlare.style.setProperty('--gy', `${(relY * 100).toFixed(1)}%`);
    }
  });

  showcaseScene.addEventListener('pointerleave', () => {
    showcaseTilt.style.transform = 'rotateX(0deg) rotateY(0deg)';
  });
}

/* =========================
   Language Management
   ========================= */
const langButtons = document.querySelectorAll('.lang-btn');

function applyLanguage(lang, persist = true) {
  state.lang = lang === 'en' ? 'en' : 'zh-CN';
  const dict = TRANSLATIONS[state.lang];

  document.documentElement.lang = state.lang;
  document.title = dict.meta.title;
  document.querySelector('meta[name="description"]')?.setAttribute('content', dict.meta.description);

  document.querySelectorAll('[data-i18n]').forEach((el) => {
    const key = el.getAttribute('data-i18n');
    const val = getByPath(dict, key);
    if (typeof val === 'string') {
      el.textContent = val;
    }
  });

  langButtons.forEach((btn) => {
    btn.setAttribute('aria-pressed', String(btn.dataset.lang === state.lang));
  });

  if (persist) {
    try {
      localStorage.setItem(STORAGE_LANG_KEY, state.lang);
    } catch {
      // Ignore
    }
  }

  updateThemeButtonLabel();
  updateMotionButtonLabel();
  renderScenario(state.scenario, false);
  renderExpStep(state.expStep);
}

langButtons.forEach((btn) => {
  btn.addEventListener('click', () => {
    if (btn.dataset.lang && btn.dataset.lang !== state.lang) {
      applyLanguage(btn.dataset.lang, true);
    }
  });
});

/* =========================
   Hero Scenario Showcase (Typewriter + Animated KPIs + Living SVG)
   ========================= */
const scenarioTabs = document.querySelectorAll('.scenario-tab');
const motionToggleBtn = document.getElementById('motion-toggle');
const scenarioKeys = Object.keys(SCENARIOS);

function animateMetricText(el, targetText) {
  if (!el) return;
  if (state.motionPaused || window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
    el.textContent = targetText;
    return;
  }

  const match = targetText.match(/^([^0-9.-]*)([0-9]+(?:\.[0-9]+)?)(.*)$/);
  if (!match) {
    el.textContent = targetText;
    return;
  }

  const [, prefix, numStr, suffix] = match;
  const targetVal = parseFloat(numStr);
  const decimals = numStr.includes('.') ? numStr.split('.')[1].length : 0;
  const startVal = targetVal * 0.72;
  const duration = 520;
  const startTime = performance.now();

  function tick(now) {
    const progress = Math.min(1, (now - startTime) / duration);
    const eased = 1 - Math.pow(1 - progress, 3);
    const current = startVal + (targetVal - startVal) * eased;
    el.textContent = `${prefix}${current.toFixed(decimals)}${suffix}`;
    if (progress < 1) {
      window.requestAnimationFrame(tick);
    } else {
      el.textContent = targetText;
    }
  }

  window.requestAnimationFrame(tick);
}

function typePrompt(text, animate = true) {
  const el = document.getElementById('stage-prompt');
  if (!el) return;
  if (state.typeTimer) {
    window.clearInterval(state.typeTimer);
    state.typeTimer = null;
  }
  if (!animate || state.motionPaused || window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
    el.textContent = text;
    return;
  }

  el.textContent = '';
  let idx = 0;
  state.typeTimer = window.setInterval(() => {
    idx += 2;
    el.textContent = text.slice(0, idx);
    if (idx >= text.length) {
      el.textContent = text;
      window.clearInterval(state.typeTimer);
      state.typeTimer = null;
    }
  }, 24);
}

function renderScenario(key, animate = true) {
  const data = SCENARIOS[key];
  if (!data) return;
  state.scenario = key;

  scenarioTabs.forEach((tab) => {
    const active = tab.dataset.scenario === key;
    tab.classList.toggle('is-active', active);
    tab.setAttribute('aria-selected', String(active));
  });

  typePrompt(data.prompt[state.lang], animate);

  data.kpis.forEach((kpi, idx) => {
    const num = idx + 1;
    document.getElementById(`kpi${num}-name`).textContent = kpi.name[state.lang];
    const valEl = document.getElementById(`kpi${num}-val`);
    if (animate) {
      animateMetricText(valEl, kpi.val);
    } else {
      valEl.textContent = kpi.val;
    }
    document.getElementById(`kpi${num}-delta`).textContent = kpi.delta;
  });

  document.getElementById('trend-title').textContent = data.trendTitle[state.lang];
  document.getElementById('trend-sub').textContent = data.trendSub[state.lang];
  document.getElementById('trend-line')?.setAttribute('d', data.line);
  document.getElementById('trend-beam')?.setAttribute('d', data.line);
  document.getElementById('trend-area')?.setAttribute('d', data.area);
  document.getElementById('trend-dot')?.setAttribute('cy', String(data.dotY));
  document.getElementById('trend-ping')?.setAttribute('cy', String(data.dotY));

  document.getElementById('bars-title').textContent = data.barsTitle[state.lang];
  document.getElementById('bars-sub').textContent = data.barsSub[state.lang];

  const list = document.getElementById('breakdown-list');
  list.replaceChildren(
    ...data.bars.map((item) => {
      const row = document.createElement('div');
      row.className = 'breakdown-item';

      const meta = document.createElement('div');
      meta.className = 'breakdown-meta';
      const span = document.createElement('span');
      span.textContent = item.label[state.lang];
      const strong = document.createElement('strong');
      strong.textContent = item.value;
      meta.append(span, strong);

      const track = document.createElement('div');
      track.className = 'breakdown-track';
      const fill = document.createElement('div');
      fill.className = 'breakdown-fill';
      fill.style.setProperty('--pct', `${item.pct}%`);
      track.appendChild(fill);

      row.append(meta, track);
      return row;
    }),
  );
}

function updateMotionButtonLabel() {
  if (!motionToggleBtn) return;
  const dict = TRANSLATIONS[state.lang].stage;
  motionToggleBtn.textContent = state.motionPaused ? dict.play : dict.pause;
  motionToggleBtn.dataset.paused = String(state.motionPaused);
}

function stopAutoCycle() {
  if (state.cycleTimer) {
    window.clearInterval(state.cycleTimer);
    state.cycleTimer = null;
  }
}

function startAutoCycle() {
  stopAutoCycle();
  const prefersNoReduced = window.matchMedia('(prefers-reduced-motion: no-preference)').matches;
  if (!prefersNoReduced || state.motionPaused) return;

  state.cycleTimer = window.setInterval(() => {
    const idx = scenarioKeys.indexOf(state.scenario);
    renderScenario(scenarioKeys[(idx + 1) % scenarioKeys.length], true);
  }, 6200);
}

scenarioTabs.forEach((tab) => {
  tab.addEventListener('click', () => {
    renderScenario(tab.dataset.scenario, true);
    if (!state.motionPaused) {
      startAutoCycle();
    }
  });
});

motionToggleBtn?.addEventListener('click', () => {
  state.motionPaused = !state.motionPaused;
  document.body.classList.toggle('is-motion-paused', state.motionPaused);
  if (state.motionPaused && showcaseTilt) {
    showcaseTilt.style.transform = 'rotateX(0deg) rotateY(0deg)';
  }
  updateMotionButtonLabel();
  if (state.motionPaused) stopAutoCycle();
  else startAutoCycle();
});

/* =========================
   How It Works Stepper
   ========================= */
const stepCards = document.querySelectorAll('.step-card');

function renderExpStep(index) {
  const item = EXP_DETAILS[index];
  if (!item) return;
  state.expStep = index;

  stepCards.forEach((card) => {
    const active = Number(card.dataset.step) === index;
    card.classList.toggle('is-active', active);
    card.setAttribute('aria-selected', String(active));
  });

  document.getElementById('exp-badge').textContent = item.badge[state.lang];
  document.getElementById('exp-detail-title').textContent = item.title[state.lang];
  document.getElementById('exp-detail-body').textContent = item.body[state.lang];

  const tagsEl = document.getElementById('exp-tags');
  tagsEl.replaceChildren(
    ...item.tags[state.lang].map((text) => {
      const span = document.createElement('span');
      span.className = 'spotlight-tag';
      span.textContent = text;
      return span;
    }),
  );
}

stepCards.forEach((card) => {
  card.addEventListener('click', () => renderExpStep(Number(card.dataset.step)));
});

/* =========================
   Mobile Menu
   ========================= */
const mobileMenuBtn = document.getElementById('mobile-menu-btn');
const mobileNav = document.getElementById('mobile-nav');

mobileMenuBtn?.addEventListener('click', () => {
  const isOpen = mobileMenuBtn.getAttribute('aria-expanded') === 'true';
  mobileMenuBtn.setAttribute('aria-expanded', String(!isOpen));
  mobileNav.hidden = isOpen;
  const dict = TRANSLATIONS[state.lang].meta;
  mobileMenuBtn.setAttribute('aria-label', isOpen ? dict.menuOpen : dict.menuClose);
});

mobileNav?.querySelectorAll('a').forEach((link) => {
  link.addEventListener('click', () => {
    mobileMenuBtn?.setAttribute('aria-expanded', 'false');
    mobileNav.hidden = true;
  });
});

/* =========================
   Scroll-Driven Fallbacks
   ========================= */
const prefersMotion = window.matchMedia('(prefers-reduced-motion: no-preference)').matches;

if (prefersMotion && !CSS.supports('animation-timeline', 'scroll()')) {
  const progressBar = document.getElementById('scroll-progress');
  const updateProgress = () => {
    const scrollable = document.documentElement.scrollHeight - window.innerHeight;
    const ratio = scrollable > 0 ? Math.min(1, Math.max(0, window.scrollY / scrollable)) : 0;
    if (progressBar) {
      progressBar.style.transform = `scaleX(${ratio})`;
    }
  };
  window.addEventListener('scroll', updateProgress, { passive: true });
  updateProgress();
}

if (prefersMotion && !CSS.supports('(animation-timeline: view()) and (animation-range: entry)')) {
  const revealEls = document.querySelectorAll('.reveal');
  revealEls.forEach((el) => el.classList.add('is-fallback-hidden'));

  const observer = new IntersectionObserver(
    (entries) => {
      for (const entry of entries) {
        if (entry.isIntersecting) {
          entry.target.classList.add('is-fallback-visible');
          observer.unobserve(entry.target);
        }
      }
    },
    { threshold: 0.12 },
  );

  revealEls.forEach((el) => observer.observe(el));
}

/* =========================
   Init
   ========================= */
applyLanguage(state.lang, false);
startAutoCycle();
