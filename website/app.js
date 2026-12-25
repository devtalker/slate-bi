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
  magneticField.redrawStatic();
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
   Plan A Enhanced: Autonomous + Pointer Interactive Magnetic Vector Field
   Pure white canvas with flowing Lissajous field probes, pointer vortex & click ripples
   ========================= */
function createMagneticField(canvas) {
  const ctx = canvas?.getContext('2d');
  if (!canvas || !ctx) {
    return { setPaused() {}, redrawStatic() {} };
  }

  const prefersReduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  let width = 0;
  let height = 0;
  let dpr = 1;
  let points = [];
  let rafId = null;
  let paused = prefersReduced;
  let time = 0;

  const pointer = { x: -9999, y: -9999, active: false };
  const ripples = [];

  function buildGrid() {
    const spacing = width < 680 ? 44 : 38;
    const cols = Math.ceil(width / spacing) + 1;
    const rows = Math.ceil(height / spacing) + 1;
    const offsetX = (width - (cols - 1) * spacing) / 2;
    const offsetY = (height - (rows - 1) * spacing) / 2;

    points = [];
    for (let r = 0; r < rows; r++) {
      for (let c = 0; c < cols; c++) {
        const bx = offsetX + c * spacing;
        const by = offsetY + r * spacing;
        points.push({
          bx,
          by,
          x: bx,
          y: by,
          vx: 0,
          vy: 0,
          angle: 0,
          energy: 0,
          hueShift: 0,
        });
      }
    }
  }

  function resize() {
    dpr = Math.min(window.devicePixelRatio || 1, 2);
    width = window.innerWidth;
    height = window.innerHeight;
    canvas.width = Math.floor(width * dpr);
    canvas.height = Math.floor(height * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    buildGrid();
    drawFrame(false);
  }

  function drawFrame(advance = true) {
    ctx.clearRect(0, 0, width, height);

    const dark = isDarkMode();
    const baseColor = dark ? [148, 163, 184] : [15, 23, 42];
    const cobalt = dark ? [56, 189, 248] : [37, 99, 235];
    const teal = dark ? [45, 212, 191] : [13, 148, 136];

    if (advance) {
      time += 0.015;
      for (let i = ripples.length - 1; i >= 0; i--) {
        ripples[i].radius += 11;
        ripples[i].strength *= 0.962;
        if (ripples[i].strength < 0.02 || ripples[i].radius > Math.max(width, height) * 1.15) {
          ripples.splice(i, 1);
        }
      }
    }

    // Two autonomous magnetic field probes gliding smoothly across the viewport
    const probe1 = {
      x: width * (0.5 + 0.34 * Math.sin(time * 0.52)),
      y: height * (0.32 + 0.2 * Math.cos(time * 0.41)),
      r: 250,
    };
    const probe2 = {
      x: width * (0.5 + 0.32 * Math.cos(time * 0.38 + 1.4)),
      y: height * (0.58 + 0.22 * Math.sin(time * 0.47 + 0.8)),
      r: 230,
    };

    const pointerRadius = 260;
    const excited = [];

    for (let i = 0; i < points.length; i++) {
      const p = points[i];
      let targetX = p.bx;
      let targetY = p.by;
      let targetAngle = Math.sin(p.bx * 0.0055 + time) * 0.42 + Math.cos(p.by * 0.0055 - time * 0.85) * 0.3;
      let energy = 0;
      let hueShift = 0.25;

      // Ambient flow wave
      if (!paused) {
        const wave = Math.sin(p.bx * 0.0065 - p.by * 0.0045 + time * 1.5);
        targetY += wave * 2.2;
      }

      // Autonomous probe 1 (cobalt energy)
      if (!paused) {
        const dx1 = probe1.x - p.bx;
        const dy1 = probe1.y - p.by;
        const d1Sq = dx1 * dx1 + dy1 * dy1;
        if (d1Sq < probe1.r * probe1.r) {
          const d1 = Math.sqrt(d1Sq) || 1;
          const f1 = Math.pow(1 - d1 / probe1.r, 1.7) * 0.68;
          targetX += (dx1 / d1) * f1 * 12;
          targetY += (dy1 / d1) * f1 * 12;
          targetAngle = Math.atan2(dy1, dx1) + 0.35;
          if (f1 > energy) {
            energy = f1;
            hueShift = 0.12;
          }
        }

        // Autonomous probe 2 (teal energy)
        const dx2 = probe2.x - p.bx;
        const dy2 = probe2.y - p.by;
        const d2Sq = dx2 * dx2 + dy2 * dy2;
        if (d2Sq < probe2.r * probe2.r) {
          const d2 = Math.sqrt(d2Sq) || 1;
          const f2 = Math.pow(1 - d2 / probe2.r, 1.7) * 0.62;
          targetX += (dx2 / d2) * f2 * 11;
          targetY += (dy2 / d2) * f2 * 11;
          targetAngle = Math.atan2(dy2, dx2) - 0.35;
          if (f2 > energy) {
            energy = f2;
            hueShift = 0.88;
          }
        }
      }

      // Pointer magnetic pull & alignment (dominant)
      if (pointer.active) {
        const dx = pointer.x - p.bx;
        const dy = pointer.y - p.by;
        const distSq = dx * dx + dy * dy;
        if (distSq < pointerRadius * pointerRadius) {
          const dist = Math.sqrt(distSq) || 1;
          const force = Math.pow(1 - dist / pointerRadius, 1.65);
          targetX += (dx / dist) * force * 22;
          targetY += (dy / dist) * force * 22;
          targetAngle = Math.atan2(dy, dx);
          energy = Math.min(1, Math.max(energy, force * 1.15));
          hueShift = 0.35 + (dx / pointerRadius) * 0.4;
        }
      }

      // Click ripple wave
      for (let r = 0; r < ripples.length; r++) {
        const rip = ripples[r];
        const dx = p.bx - rip.x;
        const dy = p.by - rip.y;
        const dist = Math.sqrt(dx * dx + dy * dy) || 1;
        const band = Math.abs(dist - rip.radius);
        if (band < 84) {
          const wave = (1 - band / 84) * rip.strength;
          targetX += (dx / dist) * wave * 20;
          targetY += (dy / dist) * wave * 20;
          energy = Math.min(1, Math.max(energy, wave));
          hueShift = 0.72;
        }
      }

      if (advance) {
        p.vx = (p.vx + (targetX - p.x) * 0.17) * 0.72;
        p.vy = (p.vy + (targetY - p.y) * 0.17) * 0.72;
        p.x += p.vx;
        p.y += p.vy;
        p.angle += (targetAngle - p.angle) * 0.2;
        p.energy += (energy - p.energy) * 0.2;
        p.hueShift += (hueShift - p.hueShift) * 0.15;
      } else {
        p.x = p.bx;
        p.y = p.by;
        p.angle = targetAngle;
        p.energy = energy * 0.65;
        p.hueShift = hueShift;
      }

      const e = p.energy;
      if (e > 0.24) {
        excited.push(p);
      }

      const mixT = Math.min(1, e * 1.35);
      const hMix = Math.min(1, Math.max(0, p.hueShift));
      const acR = cobalt[0] + (teal[0] - cobalt[0]) * hMix;
      const acG = cobalt[1] + (teal[1] - cobalt[1]) * hMix;
      const acB = cobalt[2] + (teal[2] - cobalt[2]) * hMix;

      const rCol = Math.round(baseColor[0] + (acR - baseColor[0]) * mixT);
      const gCol = Math.round(baseColor[1] + (acG - baseColor[1]) * mixT);
      const bCol = Math.round(baseColor[2] + (acB - baseColor[2]) * mixT);
      const alpha = (dark ? 0.18 : 0.15) + e * (dark ? 0.74 : 0.72);

      // Crisp precision vector tick
      const halfLen = 3.8 + e * 9.5;
      const cos = Math.cos(p.angle);
      const sin = Math.sin(p.angle);

      ctx.strokeStyle = `rgba(${rCol}, ${gCol}, ${bCol}, ${alpha.toFixed(3)})`;
      ctx.lineWidth = 1.15 + e * 1.15;
      ctx.beginPath();
      ctx.moveTo(p.x - cos * halfLen, p.y - sin * halfLen);
      ctx.lineTo(p.x + cos * halfLen, p.y + sin * halfLen);
      ctx.stroke();

      if (e > 0.18) {
        ctx.fillStyle = `rgba(${rCol}, ${gCol}, ${bCol}, ${(e * 0.82).toFixed(3)})`;
        ctx.beginPath();
        ctx.arc(p.x, p.y, 1.5 + e * 1.6, 0, Math.PI * 2);
        ctx.fill();
      }
    }

    // Geometric magnetic mesh links among nearby excited nodes
    if (excited.length > 1) {
      ctx.lineWidth = 0.95;
      for (let i = 0; i < excited.length; i++) {
        const a = excited[i];
        for (let j = i + 1; j < excited.length; j++) {
          const b = excited[j];
          const dx = a.x - b.x;
          const dy = a.y - b.y;
          const distSq = dx * dx + dy * dy;
          if (distSq < 58 * 58) {
            const linkAlpha = Math.min(a.energy, b.energy) * (1 - Math.sqrt(distSq) / 58) * (dark ? 0.44 : 0.34);
            ctx.strokeStyle = dark
              ? `rgba(56, 189, 248, ${linkAlpha.toFixed(3)})`
              : `rgba(37, 99, 235, ${linkAlpha.toFixed(3)})`;
            ctx.beginPath();
            ctx.moveTo(a.x, a.y);
            ctx.lineTo(b.x, b.y);
            ctx.stroke();
          }
        }
      }
    }

    // Crisp ripple rings on click
    for (let r = 0; r < ripples.length; r++) {
      const rip = ripples[r];
      ctx.strokeStyle = dark
        ? `rgba(45, 212, 191, ${(rip.strength * 0.35).toFixed(3)})`
        : `rgba(37, 99, 235, ${(rip.strength * 0.28).toFixed(3)})`;
      ctx.lineWidth = 1.4;
      ctx.beginPath();
      ctx.arc(rip.x, rip.y, rip.radius, 0, Math.PI * 2);
      ctx.stroke();
    }
  }

  function loop() {
    if (paused || document.hidden) {
      rafId = null;
      return;
    }
    drawFrame(true);
    rafId = window.requestAnimationFrame(loop);
  }

  function start() {
    if (!paused && !rafId && !document.hidden) {
      rafId = window.requestAnimationFrame(loop);
    }
  }

  function stop() {
    if (rafId) {
      window.cancelAnimationFrame(rafId);
      rafId = null;
    }
  }

  window.addEventListener('resize', resize);
  window.addEventListener('pointermove', (event) => {
    pointer.x = event.clientX;
    pointer.y = event.clientY;
    pointer.active = true;
  }, { passive: true });

  window.addEventListener('pointerleave', () => {
    pointer.active = false;
  });

  window.addEventListener('pointerdown', (event) => {
    if (paused) return;
    ripples.push({ x: event.clientX, y: event.clientY, radius: 12, strength: 1 });
  }, { passive: true });

  document.addEventListener('visibilitychange', () => {
    if (document.hidden) stop();
    else start();
  });

  resize();
  start();

  return {
    setPaused(nextPaused) {
      paused = nextPaused || prefersReduced;
      if (paused) {
        stop();
        drawFrame(false);
      } else {
        start();
      }
    },
    redrawStatic() {
      if (paused) {
        drawFrame(false);
      }
    },
  };
}

const magneticField = createMagneticField(document.getElementById('magnetic-field'));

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
  magneticField.setPaused(state.motionPaused);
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
