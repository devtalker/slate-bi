import { TRANSLATIONS, STAGE_SCENARIOS, ARCH_LAYERS, PIPELINE_STEPS } from './i18n.js';

const STORAGE_THEME_KEY = 'slatebi-color-scheme';
const STORAGE_LANG_KEY = 'slatebi-lang';

const state = {
  lang: document.documentElement.lang === 'en' ? 'en' : 'zh-CN',
  scenario: 'revenue',
  archLayer: 'subject',
  pipeStep: 0,
  stagePaused: false,
  stageTimer: null,
};

function getByPath(obj, path) {
  return path.split('.').reduce((acc, part) => (acc ? acc[part] : undefined), obj);
}

/* =========================
   Theme Management (Light-first)
   ========================= */
const colorSchemeMeta = document.querySelector('meta[name="color-scheme"]');
const themeToggleBtn = document.getElementById('theme-toggle');

function getCurrentTheme() {
  return colorSchemeMeta?.getAttribute('content') === 'dark' ? 'dark' : 'light';
}

function updateThemeButtonLabel() {
  if (!themeToggleBtn) return;
  const dict = TRANSLATIONS[state.lang].meta;
  const isDark = getCurrentTheme() === 'dark';
  const label = isDark ? dict.themeToLight : dict.themeToDark;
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
      // Ignore storage failures in restricted contexts
    }
  }
  updateThemeButtonLabel();
}

themeToggleBtn?.addEventListener('click', () => {
  const next = getCurrentTheme() === 'dark' ? 'light' : 'dark';
  applyTheme(next, true);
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
   Language Management (zh-CN / en)
   ========================= */
const langButtons = document.querySelectorAll('.lang-btn');

function applyLanguage(lang, persist = true) {
  state.lang = lang === 'en' ? 'en' : 'zh-CN';
  const dict = TRANSLATIONS[state.lang];

  document.documentElement.lang = state.lang;
  document.title = dict.meta.title;

  const descMeta = document.querySelector('meta[name="description"]');
  descMeta?.setAttribute('content', dict.meta.description);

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
      // Ignore storage errors
    }
  }

  updateThemeButtonLabel();
  updateMotionButtonLabel();
  renderStageScenario(state.scenario);
  renderArchLayer(state.archLayer);
  renderPipelineStep(state.pipeStep);
}

langButtons.forEach((btn) => {
  btn.addEventListener('click', () => {
    if (btn.dataset.lang && btn.dataset.lang !== state.lang) {
      applyLanguage(btn.dataset.lang, true);
    }
  });
});

/* =========================
   Hero Concept Stage
   ========================= */
const heroStage = document.getElementById('hero-stage');
const stageTabs = document.querySelectorAll('.stage-tab');
const motionToggleBtn = document.getElementById('stage-motion-toggle');
const scenarioKeys = Object.keys(STAGE_SCENARIOS);

function renderStageScenario(key) {
  const data = STAGE_SCENARIOS[key];
  if (!data) return;
  state.scenario = key;

  stageTabs.forEach((tab) => {
    const active = tab.dataset.scenario === key;
    tab.classList.toggle('is-active', active);
    tab.setAttribute('aria-selected', String(active));
  });

  document.getElementById('stage-file-name').textContent = data.file;
  document.getElementById('stage-board-title').textContent = data.board;
  document.getElementById('stage-code-content').textContent = data.code[state.lang];

  document.getElementById('kpi-1-label').textContent = data.kpi1.label[state.lang];
  document.getElementById('kpi-1-val').textContent = data.kpi1.val;
  const kpi1Delta = document.getElementById('kpi-1-delta');
  kpi1Delta.textContent = data.kpi1.delta;
  kpi1Delta.className = `kpi-delta ${data.kpi1.tone}`;

  document.getElementById('kpi-2-label').textContent = data.kpi2.label[state.lang];
  document.getElementById('kpi-2-val').textContent = data.kpi2.val;
  const kpi2Delta = document.getElementById('kpi-2-delta');
  kpi2Delta.textContent = data.kpi2.delta;
  kpi2Delta.className = `kpi-delta ${data.kpi2.tone}`;

  document.getElementById('stage-chart-title').textContent = data.chartTitle[state.lang];
  document.getElementById('stage-chart-legend').textContent = data.chartLegend[state.lang];

  document.getElementById('stage-chart-line')?.setAttribute('d', data.line);
  document.getElementById('stage-chart-area')?.setAttribute('d', data.area);
  document.getElementById('stage-chart-dot')?.setAttribute('cy', String(data.dotY));

  const bars = document.querySelectorAll('#stage-bars span');
  bars.forEach((bar, idx) => {
    if (data.bars[idx] !== undefined) {
      bar.style.setProperty('--h', `${data.bars[idx]}%`);
    }
  });
}

function updateMotionButtonLabel() {
  if (!motionToggleBtn) return;
  const dict = TRANSLATIONS[state.lang].stage;
  motionToggleBtn.textContent = state.stagePaused ? dict.play : dict.pause;
  motionToggleBtn.dataset.paused = String(state.stagePaused);
}

function stopStageAutoCycle() {
  if (state.stageTimer) {
    window.clearInterval(state.stageTimer);
    state.stageTimer = null;
  }
}

function startStageAutoCycle() {
  stopStageAutoCycle();
  const prefersNoReduced = window.matchMedia('(prefers-reduced-motion: no-preference)').matches;
  if (!prefersNoReduced || state.stagePaused) return;

  state.stageTimer = window.setInterval(() => {
    const idx = scenarioKeys.indexOf(state.scenario);
    const nextKey = scenarioKeys[(idx + 1) % scenarioKeys.length];
    renderStageScenario(nextKey);
  }, 5600);
}

stageTabs.forEach((tab) => {
  tab.addEventListener('click', () => {
    renderStageScenario(tab.dataset.scenario);
    if (!state.stagePaused) {
      startStageAutoCycle();
    }
  });
});

motionToggleBtn?.addEventListener('click', () => {
  state.stagePaused = !state.stagePaused;
  heroStage?.classList.toggle('is-paused', state.stagePaused);
  updateMotionButtonLabel();
  if (state.stagePaused) {
    stopStageAutoCycle();
  } else {
    startStageAutoCycle();
  }
});

/* =========================
   Architecture Explorer
   ========================= */
const archButtons = document.querySelectorAll('.arch-layer-btn');

function renderArchLayer(layerKey) {
  const data = ARCH_LAYERS[layerKey];
  if (!data) return;
  state.archLayer = layerKey;

  archButtons.forEach((btn) => {
    const active = btn.dataset.layer === layerKey;
    btn.classList.toggle('is-active', active);
    btn.setAttribute('aria-selected', String(active));
  });

  document.getElementById('arch-file-pill').textContent = data.file;
  document.getElementById('arch-guarantee').textContent = data.guarantee;
  document.getElementById('arch-detail-title').textContent = data.title[state.lang];
  document.getElementById('arch-detail-desc').textContent = data.desc[state.lang];
  document.getElementById('arch-code').textContent = data.code;

  const container = document.getElementById('arch-highlights');
  container.replaceChildren(
    ...data.highlights[state.lang].map((text) => {
      const span = document.createElement('span');
      span.className = 'arch-highlight-pill';
      span.textContent = text;
      return span;
    }),
  );
}

archButtons.forEach((btn) => {
  btn.addEventListener('click', () => renderArchLayer(btn.dataset.layer));
});

/* =========================
   SQL Guardrail Pipeline
   ========================= */
const pipeButtons = document.querySelectorAll('.pipe-step');

function renderPipelineStep(index) {
  const step = PIPELINE_STEPS[index];
  if (!step) return;
  state.pipeStep = index;

  pipeButtons.forEach((btn) => {
    const active = Number(btn.dataset.step) === index;
    btn.classList.toggle('is-active', active);
    btn.setAttribute('aria-selected', String(active));
  });

  document.getElementById('pipe-badge').textContent = step.badge;
  document.getElementById('pipe-title').textContent = step.title[state.lang];
  document.getElementById('pipe-desc').textContent = step.desc[state.lang];
  document.getElementById('pipe-rule').textContent = step.rule[state.lang];
}

pipeButtons.forEach((btn) => {
  btn.addEventListener('click', () => renderPipelineStep(Number(btn.dataset.step)));
});

/* =========================
   Mobile Navigation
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
   Pointer Spotlight Micro-Interaction
   ========================= */
if (window.matchMedia('(pointer: fine)').matches) {
  document.querySelectorAll('.spotlight-card').forEach((card) => {
    card.addEventListener('pointermove', (event) => {
      const rect = card.getBoundingClientRect();
      card.style.setProperty('--mx', `${event.clientX - rect.left}px`);
      card.style.setProperty('--my', `${event.clientY - rect.top}px`);
    });
  });
}

/* =========================
   Progressive Fallbacks for Scroll-Driven Animations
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
   Initial Hydration
   ========================= */
applyLanguage(state.lang, false);
startStageAutoCycle();
