const root = document.documentElement;
const read = k => { try { return localStorage.getItem(k); } catch { return null; } };
const save = (k, v) => { try { localStorage.setItem(k, v); } catch {} };

const theme = document.querySelector('#theme');
const system = matchMedia('(prefers-color-scheme: dark)');
const colorSchemeMeta = document.querySelector('meta[name="color-scheme"]');
const VALID_THEMES = new Set(['light', 'dark', 'system']);

function resolveTheme(mode) {
  const safe = VALID_THEMES.has(mode) ? mode : 'light';
  const resolved = safe === 'system' ? (system.matches ? 'dark' : 'light') : safe;
  root.dataset.bsTheme = resolved;
  if (colorSchemeMeta) {
    colorSchemeMeta.content = safe === 'system' ? 'light dark' : safe;
  }
  if (theme && theme.value !== safe) theme.value = safe;
}

if (theme) {
  const saved = read('piksel-theme') || 'light';
  resolveTheme(saved);
  theme.onchange = () => {
    save('piksel-theme', theme.value);
    resolveTheme(theme.value);
  };
  system.addEventListener('change', () => resolveTheme(theme.value));
  window.addEventListener('storage', event => {
    if (event.key === 'piksel-theme') resolveTheme(event.newValue || 'light');
  });
}

const reveal = document.querySelector('#reveal');
if (reveal) {
  reveal.onclick = () => {
    const p = document.querySelector('#password');
    p.type = p.type === 'password' ? 'text' : 'password';
    reveal.setAttribute('aria-pressed', p.type === 'text');
    reveal.setAttribute('aria-label', p.type === 'text' ? 'Parolayı gizle' : 'Parolayı göster');
  };
}

const form = document.querySelector('.login-form');
if (form && form.tagName === 'FORM') {
  form.onsubmit = () => {
    const b = form.querySelector('.primary');
    if (b) {
      b.disabled = true;
      b.textContent = 'Giriş yapılıyor…';
    }
  };
}

const collapse = document.querySelector('#collapse');
const mobile = matchMedia('(max-width:730px)');
if (collapse) {
  function syncNavigation() {
    root.classList.toggle('collapsed', !mobile.matches && read('piksel-nav') === 'small');
    if (!mobile.matches) root.classList.remove('mobile-open');
    collapse.setAttribute(
      'aria-expanded',
      mobile.matches ? root.classList.contains('mobile-open') : !root.classList.contains('collapsed')
    );
  }
  collapse.onclick = () => {
    if (mobile.matches) root.classList.toggle('mobile-open');
    else save('piksel-nav', root.classList.contains('collapsed') ? 'wide' : 'small');
    syncNavigation();
  };
  syncNavigation();
  mobile.addEventListener('change', syncNavigation);
  const nav = document.querySelector('#sidebar nav');
  if (nav) {
    nav.addEventListener('click', event => {
      const summary = event.target.closest('summary');
      if (summary && root.classList.contains('collapsed')) {
        event.preventDefault();
        save('piksel-nav', 'wide');
        syncNavigation();
        summary.parentElement.open = true;
        summary.scrollIntoView({ block: 'nearest' });
      }
      if (event.target.closest('a')) {
        root.classList.remove('mobile-open');
        syncNavigation();
      }
    });
  }
}

const canvas = document.querySelector('#world');
if (canvas) drawWorld(canvas);

// Pixel-art archipelago in Palet A (graphite night sky, warm terracotta roof, emerald pines & flag).
function drawWorld(canvas) {
  canvas.width = 360;
  canvas.height = 470;
  canvas.style.imageRendering = 'pixelated';
  const g = canvas.getContext('2d');
  let seed = 819;
  const rand = () => ((seed = (1664525 * seed + 1013904223) >>> 0) / 4294967296);
  const rect = (x, y, w, h, c) => { g.fillStyle = c; g.fillRect(Math.round(x), Math.round(y), w, h); };
  const poly = (points, c) => {
    g.fillStyle = c;
    g.beginPath();
    points.forEach(([x, y], i) => (i ? g.lineTo(Math.round(x), Math.round(y)) : g.moveTo(x, y)));
    g.closePath();
    g.fill();
  };

  // Deep graphite sky & crisp stars
  rect(0, 0, 360, 470, '#14161D');
  for (let i = 0; i < 145; i++) {
    rect(rand() * 360, rand() * 370, 1, 1, rand() < 0.45 ? '#555C72' : '#353A4A');
  }

  // Layered graphite mountain ridges
  for (let k = 0; k < 3; k++) {
    const pts = [[0, 410], [0, 268 - k * 12]];
    for (let x = 0; x <= 375; x += 15) {
      pts.push([x, 245 + k * 29 + Math.sin(x * 0.036 + k) * 19 + rand() * 19]);
    }
    pts.push([375, 470], [0, 470]);
    poly(pts, ['#232734', '#1C1F2A', '#161922'][k]);
  }

  function block(x, y, w, d, h, top, left, right) {
    poly([[x - w, y], [x, y + d], [x, y + d + h], [x - w, y + h]], left);
    poly([[x, y + d], [x + w, y], [x + w, y + h], [x, y + d + h]], right);
    poly([[x - w, y], [x, y - d], [x + w, y], [x, y + d]], top);
  }

  function tree(x, y, h) {
    rect(x - 1, y - 8, 3, 9, '#5E4B3E');
    for (let j = 0; j < 3; j++) {
      const b = y - 4 - j * h * 0.21;
      const w = h * (0.28 - j * 0.045);
      poly([[x, b - h * 0.55], [x - w, b], [x, b + 2]], '#266E58');
      poly([[x, b - h * 0.55], [x, b + 2], [x + w, b]], '#184A3C');
      rect(x - 1, b - h * 0.54, 2, 3, '#63B896');
    }
  }

  // Floating archipelago blocks
  const tiles = [];
  for (let a = -10; a < 10; a++) {
    for (let b = -8; b < 9; b++) {
      const r = Math.min(((a + 3) / 5.8) ** 2 + ((b - 1) / 4.4) ** 2, ((a - 5) / 3.9) ** 2 + ((b + 4) / 3.0) ** 2);
      if (r < 1 + (rand() - 0.5) * 0.18) {
        const x = 175 + (a - b) * 9;
        const y = 235 + (a + b) * 4;
        const h = 9 + Math.floor((1 - r) * 17 + rand() * 7);
        tiles.push({ x, y, h, a, b });
      }
    }
  }
  tiles.sort((a, b) => a.y - b.y);
  for (const t of tiles) {
    block(
      t.x, t.y, 9, 4, t.h,
      ['#789474', '#84A07D', '#6D8A6D', '#8EA584'][Math.floor(rand() * 4)],
      '#3B3F4C',
      '#2A2D38'
    );
    rect(t.x - 7, t.y + 6, 3, 3, '#525766');
  }

  // Timber bridge
  for (let i = 0; i < 11; i++) {
    const x = 193 + i * 4;
    const y = 220 - i * 0.4;
    rect(x, y, 4, 4, '#C89B71');
    if (i % 3 === 0) rect(x, y - 4, 1, 5, '#8C6E52');
  }

  // Pine trees
  for (const t of tiles) {
    if ((t.b > 1 && rand() < 0.32) || (t.a < 0 && t.b < 1 && rand() < 0.24)) {
      tree(t.x, t.y, 13 + rand() * 15);
    }
  }

  // Warm stone watchtower + terracotta roof + emerald pennant
  const x = 238;
  const y = 232;
  block(x, y, 13, 6, 6, '#B8B3AA', '#85817A', '#63605B');
  block(x, y - 27, 10, 5, 28, '#DCD7CE', '#BDB7AD', '#8C877E');
  rect(x - 7, y - 19, 3, 5, '#F59E0B');
  rect(x + 3, y - 16, 3, 7, '#2A2D38');
  block(x, y - 30, 13, 6, 5, '#CCC6BC', '#9B958B', '#767169');
  poly([[x - 14, y - 30], [x, y - 51], [x, y - 24]], '#E07A47');
  poly([[x, y - 51], [x + 14, y - 30], [x, y - 24]], '#B5582C');
  rect(x, y - 60, 1, 11, '#D4CFC6');
  poly([[x + 1, y - 60], [x + 11, y - 58], [x + 1, y - 55]], '#10B981');

  // Sky-blue waterfall
  for (let i = 0; i < 7; i++) {
    const wx = 125 + i;
    rect(wx, 251 + (i >> 1), 1, 23 + rand() * 9, ['#38BDF8', '#7DD3FC', '#0EA5E9'][i % 3]);
  }
}
