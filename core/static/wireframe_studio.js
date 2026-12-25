(() => {
  const bpScript = document.getElementById('wf-blueprints');
  const palScript = document.getElementById('wf-palettes');
  const dialog = document.getElementById('wf-studio-dialog');
  if (!bpScript || !palScript || !dialog) return;

  const ORIGINALS = JSON.parse(bpScript.textContent || '{}');
  const PALETTES = JSON.parse(palScript.textContent || '{}');
  const SNAP = 8;

  const svgStage = document.getElementById('wf-editor-svg');
  const layersEl = document.getElementById('wf-layers-list');
  const titleEl = document.getElementById('wf-studio-title');
  const artboardEl = document.getElementById('wf-studio-artboard');
  const statusEl = document.getElementById('wf-studio-status');
  const themeSel = document.getElementById('wf-export-theme');
  const snapToggle = document.getElementById('wf-snap-toggle');
  const jsonInput = document.getElementById('wf-json-import');

  const fName = document.getElementById('wf-prop-name');
  const fLabel = document.getElementById('wf-prop-label');
  const fTone = document.getElementById('wf-prop-tone');
  const fX = document.getElementById('wf-prop-x');
  const fY = document.getElementById('wf-prop-y');
  const fW = document.getElementById('wf-prop-w');
  const fH = document.getElementById('wf-prop-h');
  const fRx = document.getElementById('wf-prop-rx');
  const inspectorBody = document.getElementById('wf-inspector-fields');
  const inspectorEmpty = document.getElementById('wf-inspector-empty');

  let state = null;
  let selectedId = null;
  let drag = null;
  let seq = 100;

  const snap = v => (snapToggle && snapToggle.checked ? Math.round(v / SNAP) * SNAP : Math.round(v));
  const clamp = (v, min, max) => Math.max(min, Math.min(max, v));
  const clone = obj => JSON.parse(JSON.stringify(obj));

  function safeId(raw) {
    return String(raw || 'Layer').replace(/[^A-Za-z0-9_-]+/g, '_').replace(/^_+|_+$/g, '') || 'Layer';
  }

  function escXml(str) {
    return String(str || '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function flash(msg) {
    if (!statusEl) return;
    statusEl.textContent = msg;
    clearTimeout(flash._t);
    flash._t = setTimeout(() => { statusEl.textContent = ''; }, 3600);
  }

  function currentTheme() {
    return themeSel?.value === 'dark' ? 'dark' : 'light';
  }

  function buildStandaloneSvg(bp, theme) {
    const pal = PALETTES[theme === 'dark' ? 'dark' : 'light'] || PALETTES.light;
    const W = bp.width;
    const H = bp.height;
    const isMobile = bp.platform === 'mobile';
    const artId = safeId(`${bp.genre}_${bp.screen_id}_${bp.platform}`);
    const out = [
      `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" fill="none" xmlns="http://www.w3.org/2000/svg">`,
      `  <g id="${artId}">`,
      `    <rect id="Artboard_Background" x="0" y="0" width="${W}" height="${H}" rx="${isMobile ? 48 : 24}" fill="${pal.bg}" stroke="${pal.safe}" stroke-width="6"/>`,
    ];
    if (isMobile) {
      out.push(`    <g id="Safe_Area_Guides">`);
      out.push(`      <rect x="${W / 2 - 120}" y="28" width="240" height="28" rx="14" fill="${pal.safe}"/>`);
      out.push(`      <rect x="${W / 2 - 150}" y="${H - 44}" width="300" height="16" rx="8" fill="${pal.safe}"/>`);
      out.push(`      <rect x="48" y="96" width="${W - 96}" height="${H - 184}" rx="28" fill="none" stroke="${pal.safe}" stroke-width="3" stroke-dasharray="14 10"/>`);
      out.push(`    </g>`);
    } else {
      out.push(`    <g id="Safe_Area_Guides">`);
      out.push(`      <rect x="56" y="48" width="${W - 112}" height="${H - 96}" rx="18" fill="none" stroke="${pal.safe}" stroke-width="3" stroke-dasharray="14 10"/>`);
      out.push(`    </g>`);
    }
    for (const l of bp.layers) {
      const [fill, stroke, ink] = pal[l.tone] || pal.neutral;
      const lines = String(l.label || '').split('\n').map(s => s.trim()).filter(Boolean);
      const isTopLabel = l.label_align === 'top' || l.kind === 'backdrop';
      const maxLen = Math.max(8, ...lines.map(s => s.length));
      const fontSize = isTopLabel
        ? Math.max(24, Math.min(36, Math.floor((l.w / maxLen) * 1.35)))
        : Math.max(24, Math.min(40, Math.floor(Math.min((l.w / maxLen) * 1.45, l.h * 0.34))));
      out.push(`    <g id="${safeId(l.name)}">`);
      out.push(`      <rect x="${l.x}" y="${l.y}" width="${l.w}" height="${l.h}" rx="${l.rx || 16}" fill="${fill}" stroke="${stroke}" stroke-width="4"/>`);
      if (lines.length) {
        const cx = Math.round(l.x + l.w / 2);
        const lh = fontSize * 1.25;
        const sy = isTopLabel
          ? l.y + 36 + fontSize * 0.85
          : l.y + l.h / 2 - ((lines.length - 1) * lh) / 2 + fontSize * 0.35;
        lines.forEach((ln, idx) => {
          out.push(
            `      <text x="${cx}" y="${Math.round(sy + idx * lh)}" fill="${ink}" font-family="Inter, Segoe UI, Arial, sans-serif" font-size="${fontSize}" font-weight="700" text-anchor="middle">${escXml(ln)}</text>`
          );
        });
      }
      out.push(`    </g>`);
    }
    out.push(`  </g>`);
    out.push(`</svg>`);
    return out.join('\n');
  }

  async function copySvgToFigma(bp, theme) {
    const svg = buildStandaloneSvg(bp, theme);
    try {
      await navigator.clipboard.writeText(svg);
      flash("Figma'ya yapıştırmak için katmanlı SVG kopyalandı (Ctrl+V).");
      return true;
    } catch {
      const ta = document.createElement('textarea');
      ta.value = svg;
      document.body.appendChild(ta);
      ta.select();
      document.execCommand('copy');
      ta.remove();
      flash("Katmanlı SVG panoya kopyalandı (Figma'da Ctrl+V).");
      return true;
    }
  }

  function triggerDownload(blob, filename) {
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  function exportPng(bp, theme) {
    const svg = buildStandaloneSvg(bp, theme);
    const img = new Image();
    const blob = new Blob([svg], { type: 'image/svg+xml;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    img.onload = () => {
      const canvas = document.createElement('canvas');
      canvas.width = bp.width;
      canvas.height = bp.height;
      const ctx = canvas.getContext('2d');
      ctx.drawImage(img, 0, 0, bp.width, bp.height);
      URL.revokeObjectURL(url);
      canvas.toBlob(pngBlob => {
        if (pngBlob) {
          triggerDownload(pngBlob, `piksel-wireframe-${bp.genre}-${bp.screen_id}-${bp.platform}.png`);
          flash(`PNG indirildi (${bp.width}×${bp.height}).`);
        }
      }, 'image/png');
    };
    img.onerror = () => {
      URL.revokeObjectURL(url);
      flash('PNG oluşturulamadı, SVG indirmeyi deneyin.');
    };
    img.src = url;
  }

  function selectedLayer() {
    if (!state || !selectedId) return null;
    return state.layers.find(l => l.id === selectedId) || null;
  }

  function renderCanvas() {
    if (!state) return;
    const pal = PALETTES[currentTheme()] || PALETTES.light;
    const W = state.width;
    const H = state.height;
    const isMobile = state.platform === 'mobile';
    svgStage.setAttribute('viewBox', `0 0 ${W} ${H}`);
    svgStage.classList.toggle('is-mobile', isMobile);
    svgStage.classList.toggle('is-steam', !isMobile);

    const NS = 'http://www.w3.org/2000/svg';
    svgStage.replaceChildren();

    const el = (tag, attrs = {}) => {
      const node = document.createElementNS(NS, tag);
      for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, String(v));
      return node;
    };

    // Artboard background + subtle grid
    const defs = el('defs');
    const pat = el('pattern', { id: 'wf-grid-pat', width: 64, height: 64, patternUnits: 'userSpaceOnUse' });
    pat.appendChild(el('path', { d: 'M 64 0 L 0 0 0 64', fill: 'none', stroke: pal.safe, 'stroke-width': 1.5, opacity: 0.45 }));
    defs.appendChild(pat);
    svgStage.appendChild(defs);

    svgStage.appendChild(el('rect', {
      x: 0, y: 0, width: W, height: H, rx: isMobile ? 48 : 24,
      fill: pal.bg, stroke: pal.safe, 'stroke-width': 6,
      'data-artboard': '1',
    }));
    svgStage.appendChild(el('rect', {
      x: 0, y: 0, width: W, height: H, rx: isMobile ? 48 : 24,
      fill: 'url(#wf-grid-pat)', 'pointer-events': 'none',
    }));

    if (isMobile) {
      svgStage.appendChild(el('rect', { x: W / 2 - 120, y: 28, width: 240, height: 28, rx: 14, fill: pal.safe, 'pointer-events': 'none' }));
      svgStage.appendChild(el('rect', { x: W / 2 - 150, y: H - 44, width: 300, height: 16, rx: 8, fill: pal.safe, 'pointer-events': 'none' }));
      svgStage.appendChild(el('rect', { x: 48, y: 96, width: W - 96, height: H - 184, rx: 28, fill: 'none', stroke: pal.safe, 'stroke-width': 3, 'stroke-dasharray': '14 10', 'pointer-events': 'none' }));
    } else {
      svgStage.appendChild(el('rect', { x: 56, y: 48, width: W - 112, height: H - 96, rx: 18, fill: 'none', stroke: pal.safe, 'stroke-width': 3, 'stroke-dasharray': '14 10', 'pointer-events': 'none' }));
    }

    for (const l of state.layers) {
      const [fill, stroke, ink] = pal[l.tone] || pal.neutral;
      const g = el('g', { 'data-layer-id': l.id, class: 'wf-node' + (l.id === selectedId ? ' is-selected' : '') });
      g.appendChild(el('rect', {
        x: l.x, y: l.y, width: l.w, height: l.h, rx: l.rx || 16,
        fill, stroke, 'stroke-width': 4,
      }));
      const lines = String(l.label || '').split('\n').map(s => s.trim()).filter(Boolean);
      if (lines.length) {
        const isTopLabel = l.label_align === 'top' || l.kind === 'backdrop';
        const maxLen = Math.max(8, ...lines.map(s => s.length));
        const fontSize = isTopLabel
          ? Math.max(24, Math.min(36, Math.floor((l.w / maxLen) * 1.35)))
          : Math.max(24, Math.min(40, Math.floor(Math.min((l.w / maxLen) * 1.45, l.h * 0.34))));
        const cx = Math.round(l.x + l.w / 2);
        const lh = fontSize * 1.25;
        const sy = isTopLabel
          ? l.y + 36 + fontSize * 0.85
          : l.y + l.h / 2 - ((lines.length - 1) * lh) / 2 + fontSize * 0.35;
        lines.forEach((ln, idx) => {
          const t = el('text', {
            x: cx, y: Math.round(sy + idx * lh), fill: ink,
            'font-family': 'Inter, Segoe UI, Arial, sans-serif',
            'font-size': fontSize, 'font-weight': 700, 'text-anchor': 'middle',
            'pointer-events': 'none',
          });
          t.textContent = ln;
          g.appendChild(t);
        });
      }
      if (l.id === selectedId) {
        g.appendChild(el('rect', {
          x: l.x - 6, y: l.y - 6, width: l.w + 12, height: l.h + 12, rx: (l.rx || 16) + 4,
          fill: 'none', stroke: '#0EA5E9', 'stroke-width': 5, 'stroke-dasharray': '12 8',
          'pointer-events': 'none',
        }));
        g.appendChild(el('rect', {
          x: l.x + l.w - 18, y: l.y + l.h - 18, width: 36, height: 36, rx: 8,
          fill: '#0EA5E9', stroke: '#FFFFFF', 'stroke-width': 5,
          'data-resize-id': l.id, class: 'wf-resize-handle',
        }));
      }
      svgStage.appendChild(g);
    }
  }

  function renderLayersList() {
    if (!state || !layersEl) return;
    layersEl.replaceChildren();
    state.layers.forEach((l, idx) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'wf-layer-item' + (l.id === selectedId ? ' is-active' : '');
      btn.innerHTML = `<span class="wf-layer-name"></span><small class="mono">${l.w}×${l.h}</small>`;
      btn.querySelector('.wf-layer-name').textContent = `${idx + 1}. ${l.name}`;
      btn.addEventListener('click', () => { selectedId = l.id; syncUI(); });
      layersEl.appendChild(btn);
    });
  }

  function renderInspector() {
    const l = selectedLayer();
    if (!l) {
      inspectorBody.hidden = true;
      inspectorEmpty.hidden = false;
      return;
    }
    inspectorBody.hidden = false;
    inspectorEmpty.hidden = true;
    fName.value = l.name;
    fLabel.value = l.label;
    fTone.value = l.tone || 'neutral';
    fX.value = l.x;
    fY.value = l.y;
    fW.value = l.w;
    fH.value = l.h;
    fRx.value = l.rx || 0;
  }

  function syncUI() {
    renderCanvas();
    renderLayersList();
    renderInspector();
  }

  function openEditor(screenId) {
    const base = ORIGINALS[screenId];
    if (!base) return;
    state = clone(base);
    selectedId = state.layers[0]?.id || null;
    titleEl.textContent = state.title;
    artboardEl.textContent = `${state.width}×${state.height} · ${state.platform === 'mobile' ? 'Mobil 9:16' : 'Steam/PC 16:9'}`;
    if (themeSel) {
      themeSel.value = document.documentElement.dataset.bsTheme === 'dark' ? 'dark' : 'light';
    }
    syncUI();
    dialog.showModal();
  }

  function splitSelected(axis) {
    const l = selectedLayer();
    if (!l) return flash('Bölmek için önce bir katman seçin.');
    const gap = 24;
    if (axis === 'h') {
      if (l.h < 120) return flash('Katman yatay bölünmek için çok ince.');
      const half = snap((l.h - gap) / 2);
      const bottomH = l.h - half - gap;
      const copy = {
        ...clone(l),
        id: `L${++seq}`,
        name: `${l.name}_Alt`,
        y: l.y + half + gap,
        h: Math.max(48, bottomH),
      };
      l.h = Math.max(48, half);
      const idx = state.layers.indexOf(l);
      state.layers.splice(idx + 1, 0, copy);
      selectedId = copy.id;
      flash('Katman yatay olarak 2 satıra bölündü.');
    } else {
      if (l.w < 140) return flash('Katman dikey bölünmek için çok dar.');
      const half = snap((l.w - gap) / 2);
      const rightW = l.w - half - gap;
      const copy = {
        ...clone(l),
        id: `L${++seq}`,
        name: `${l.name}_Sag`,
        x: l.x + half + gap,
        w: Math.max(64, rightW),
      };
      l.w = Math.max(64, half);
      const idx = state.layers.indexOf(l);
      state.layers.splice(idx + 1, 0, copy);
      selectedId = copy.id;
      flash('Katman dikey olarak 2 sütuna bölündü.');
    }
    syncUI();
  }

  function addComponent(kind) {
    if (!state) return;
    const W = state.width;
    const H = state.height;
    const presets = {
      panel: { name: 'Yeni_Panel', label: 'PANEL / ALAN', w: 440, h: 260, rx: 24, tone: 'panel' },
      button: { name: 'Yeni_Buton', label: 'AKSİYON BUTONU', w: 420, h: 128, rx: 24, tone: 'accent' },
      bar: { name: 'Yeni_HUD_Bar', label: 'HUD ÇUBUĞU', w: 560, h: 96, rx: 20, tone: 'emerald' },
      card: { name: 'Yeni_Kart', label: 'KART', w: 320, h: 320, rx: 24, tone: 'sky' },
      badge: { name: 'Yeni_Rozet', label: 'ROZET', w: 240, h: 104, rx: 52, tone: 'amber' },
    };
    const p = presets[kind] || presets.panel;
    const layer = {
      id: `L${++seq}`,
      name: `${p.name}_${seq - 100}`,
      kind,
      label: p.label,
      x: snap((W - p.w) / 2),
      y: snap((H - p.h) / 2),
      w: p.w,
      h: p.h,
      rx: p.rx,
      tone: p.tone,
    };
    state.layers.push(layer);
    selectedId = layer.id;
    syncUI();
    flash(`"${layer.name}" eklendi.`);
  }

  // Pointer drag & resize on SVG artboard
  function svgCoords(ev) {
    const rect = svgStage.getBoundingClientRect();
    return {
      x: ((ev.clientX - rect.left) / rect.width) * state.width,
      y: ((ev.clientY - rect.top) / rect.height) * state.height,
    };
  }

  svgStage.addEventListener('pointerdown', ev => {
    if (!state) return;
    const resizeTarget = ev.target.closest('[data-resize-id]');
    if (resizeTarget) {
      const l = state.layers.find(it => it.id === resizeTarget.dataset.resizeId);
      if (!l) return;
      const pt = svgCoords(ev);
      drag = { mode: 'resize', layer: l, startX: pt.x, startY: pt.y, origW: l.w, origH: l.h };
      svgStage.setPointerCapture(ev.pointerId);
      ev.preventDefault();
      return;
    }
    const node = ev.target.closest('[data-layer-id]');
    if (node) {
      const l = state.layers.find(it => it.id === node.dataset.layerId);
      if (!l) return;
      selectedId = l.id;
      const pt = svgCoords(ev);
      drag = { mode: 'move', layer: l, startX: pt.x, startY: pt.y, origX: l.x, origY: l.y };
      svgStage.setPointerCapture(ev.pointerId);
      syncUI();
      ev.preventDefault();
      return;
    }
    if (ev.target.dataset.artboard) {
      selectedId = null;
      syncUI();
    }
  });

  svgStage.addEventListener('pointermove', ev => {
    if (!drag || !state) return;
    const pt = svgCoords(ev);
    const dx = pt.x - drag.startX;
    const dy = pt.y - drag.startY;
    const l = drag.layer;
    if (drag.mode === 'move') {
      l.x = clamp(snap(drag.origX + dx), 0, state.width - l.w);
      l.y = clamp(snap(drag.origY + dy), 0, state.height - l.h);
    } else {
      l.w = clamp(snap(drag.origW + dx), 64, state.width - l.x);
      l.h = clamp(snap(drag.origH + dy), 48, state.height - l.y);
    }
    renderCanvas();
    renderInspector();
  });

  const endDrag = () => {
    if (!drag) return;
    drag = null;
    renderLayersList();
  };
  svgStage.addEventListener('pointerup', endDrag);
  svgStage.addEventListener('pointercancel', endDrag);

  // Inspector input bindings
  const bindInput = (el, fn) => el && el.addEventListener('input', () => {
    const l = selectedLayer();
    if (!l) return;
    fn(l, el.value);
    renderCanvas();
    renderLayersList();
  });
  bindInput(fName, (l, v) => { l.name = v; });
  bindInput(fLabel, (l, v) => { l.label = v; });
  bindInput(fTone, (l, v) => { l.tone = v; });
  bindInput(fX, (l, v) => { l.x = clamp(parseInt(v, 10) || 0, 0, state.width - l.w); });
  bindInput(fY, (l, v) => { l.y = clamp(parseInt(v, 10) || 0, 0, state.height - l.h); });
  bindInput(fW, (l, v) => { l.w = clamp(parseInt(v, 10) || 64, 64, state.width - l.x); });
  bindInput(fH, (l, v) => { l.h = clamp(parseInt(v, 10) || 48, 48, state.height - l.y); });
  bindInput(fRx, (l, v) => { l.rx = clamp(parseInt(v, 10) || 0, 0, 200); });
  themeSel?.addEventListener('change', renderCanvas);

  // Studio toolbar & inspector actions
  dialog.addEventListener('click', ev => {
    const btn = ev.target.closest('[data-wf-action]');
    if (!btn || !state) return;
    const act = btn.dataset.wfAction;
    if (act === 'close') { dialog.close(); return; }
    if (act.startsWith('add-')) { addComponent(act.slice(4)); return; }
    if (act === 'split-h') { splitSelected('h'); return; }
    if (act === 'split-v') { splitSelected('v'); return; }
    if (act === 'duplicate') {
      const l = selectedLayer();
      if (!l) return;
      const copy = { ...clone(l), id: `L${++seq}`, name: `${l.name}_Kopya`, x: Math.min(state.width - l.w, l.x + 32), y: Math.min(state.height - l.h, l.y + 32) };
      state.layers.push(copy);
      selectedId = copy.id;
      syncUI();
      return;
    }
    if (act === 'delete') {
      const idx = state.layers.findIndex(l => l.id === selectedId);
      if (idx < 0) return;
      state.layers.splice(idx, 1);
      selectedId = state.layers[Math.min(idx, state.layers.length - 1)]?.id || null;
      syncUI();
      return;
    }
    if (act === 'layer-up' || act === 'layer-down') {
      const idx = state.layers.findIndex(l => l.id === selectedId);
      if (idx < 0) return;
      const swap = act === 'layer-up' ? idx + 1 : idx - 1;
      if (swap < 0 || swap >= state.layers.length) return;
      [state.layers[idx], state.layers[swap]] = [state.layers[swap], state.layers[idx]];
      syncUI();
      return;
    }
    if (act === 'reset') {
      state = clone(ORIGINALS[state.screen_id]);
      selectedId = state.layers[0]?.id || null;
      syncUI();
      flash('Şablon varsayılan haline sıfırlandı.');
      return;
    }
    if (act === 'copy-figma') { copySvgToFigma(state, currentTheme()); return; }
    if (act === 'download-svg') {
      const svg = buildStandaloneSvg(state, currentTheme());
      triggerDownload(new Blob([svg], { type: 'image/svg+xml;charset=utf-8' }), `piksel-wireframe-${state.genre}-${state.screen_id}-${state.platform}.svg`);
      flash('Figma uyumlu katmanlı SVG indirildi.');
      return;
    }
    if (act === 'download-png') { exportPng(state, currentTheme()); return; }
    if (act === 'download-json') {
      const json = JSON.stringify(state, null, 2);
      triggerDownload(new Blob([json], { type: 'application/json;charset=utf-8' }), `piksel-wireframe-${state.genre}-${state.screen_id}-${state.platform}.json`);
      flash('Düzenlenebilir wireframe JSON indirildi.');
      return;
    }
    if (act === 'import-json') { jsonInput?.click(); }
  });

  jsonInput?.addEventListener('change', async () => {
    const file = jsonInput.files?.[0];
    jsonInput.value = '';
    if (!file || !state) return;
    try {
      const parsed = JSON.parse(await file.text());
      if (!Array.isArray(parsed.layers) || !parsed.width || !parsed.height) throw new Error('bad');
      state = {
        ...state,
        width: clamp(parseInt(parsed.width, 10) || state.width, 320, 3840),
        height: clamp(parseInt(parsed.height, 10) || state.height, 320, 3840),
        layers: parsed.layers.slice(0, 80).map((l, i) => ({
          id: `L${++seq + i}`,
          name: String(l.name || `Katman_${i + 1}`).slice(0, 64),
          kind: String(l.kind || 'panel'),
          label: String(l.label || '').slice(0, 120),
          label_align: l.label_align === 'top' || l.kind === 'backdrop' ? 'top' : 'center',
          x: Math.max(0, parseInt(l.x, 10) || 0),
          y: Math.max(0, parseInt(l.y, 10) || 0),
          w: Math.max(48, parseInt(l.w, 10) || 200),
          h: Math.max(36, parseInt(l.h, 10) || 100),
          rx: Math.max(0, parseInt(l.rx, 10) || 16),
          tone: ['neutral', 'panel', 'accent', 'emerald', 'sky', 'amber', 'danger'].includes(l.tone) ? l.tone : 'neutral',
        })),
      };
      selectedId = state.layers[0]?.id || null;
      syncUI();
      flash('JSON şablonu stüdyoya yüklendi.');
    } catch {
      flash('Geçersiz wireframe JSON dosyası.');
    }
  });

  // Keyboard navigation inside editor
  dialog.addEventListener('keydown', ev => {
    if (['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement?.tagName)) return;
    const l = selectedLayer();
    if (!l) return;
    const step = ev.shiftKey ? 32 : SNAP;
    if (ev.key === 'ArrowLeft') { l.x = Math.max(0, l.x - step); ev.preventDefault(); syncUI(); }
    else if (ev.key === 'ArrowRight') { l.x = Math.min(state.width - l.w, l.x + step); ev.preventDefault(); syncUI(); }
    else if (ev.key === 'ArrowUp') { l.y = Math.max(0, l.y - step); ev.preventDefault(); syncUI(); }
    else if (ev.key === 'ArrowDown') { l.y = Math.min(state.height - l.h, l.y + step); ev.preventDefault(); syncUI(); }
    else if (ev.key === 'Delete' || ev.key === 'Backspace') {
      ev.preventDefault();
      dialog.querySelector('[data-wf-action="delete"]')?.click();
    }
  });

  // Card quick buttons on main gallery
  document.addEventListener('click', ev => {
    const openBtn = ev.target.closest('[data-wf-open]');
    if (openBtn) {
      ev.preventDefault();
      openEditor(openBtn.dataset.wfOpen);
      return;
    }
    const copyBtn = ev.target.closest('[data-wf-copy]');
    if (copyBtn) {
      ev.preventDefault();
      const bp = ORIGINALS[copyBtn.dataset.wfCopy];
      if (!bp) return;
      const theme = document.documentElement.dataset.bsTheme === 'dark' ? 'dark' : 'light';
      copySvgToFigma(bp, theme).then(() => {
        const orig = copyBtn.textContent;
        copyBtn.textContent = 'Kopyalandı!';
        setTimeout(() => { copyBtn.textContent = orig; }, 1800);
      });
    }
  });
})();
