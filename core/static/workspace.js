(() => {
  const header = document.querySelector('.bar');
  const sidebar = document.getElementById('sidebar');
  const toggle = document.getElementById('collapse');
  if (!header || !sidebar) return;

  const updateHeader = () => document.documentElement.style.setProperty(
    '--header-height', header.getBoundingClientRect().height + 'px'
  );
  updateHeader();
  new ResizeObserver(updateHeader).observe(header);

  const closeMenu = () => {
    if (!document.documentElement.classList.contains('mobile-open')) return;
    document.documentElement.classList.remove('mobile-open');
    toggle.setAttribute('aria-expanded', 'false');
  };

  document.addEventListener('click', event => {
    if (event.target.closest('dialog')) return;
    if (!sidebar.contains(event.target) && !toggle.contains(event.target)) closeMenu();
    for (const menu of document.querySelectorAll('.bar details[open], details.export-menu[open], details.cover-drawer[open]')) {
      if (!menu.contains(event.target)) menu.open = false;
    }
  });

  document.addEventListener('keydown', event => {
    if (event.key !== 'Escape' || document.querySelector('dialog[open]')) return;
    if (document.documentElement.classList.contains('mobile-open')) {
      closeMenu();
      toggle.focus();
    }
    for (const menu of document.querySelectorAll('.bar details[open], details.export-menu[open], details.cover-drawer[open]')) {
      menu.open = false;
      menu.querySelector('summary')?.focus();
    }
  });

  // Confirmation modal dialog
  const dialog = document.getElementById('confirmation');
  if (dialog) {
    const accept = dialog.querySelector('[data-accept]');
    let pendingForm;
    let opener;
    document.addEventListener('submit', event => {
      const form = event.target;
      if (!form.hasAttribute('data-confirm') || form.dataset.confirmed) return;
      event.preventDefault();
      pendingForm = form;
      opener = event.submitter;
      dialog.querySelector('#confirm-question').textContent = form.dataset.confirm;
      accept.textContent = form.dataset.confirmLabel || 'Onayla';
      dialog.showModal();
    });
    dialog.querySelector('[data-cancel]')?.addEventListener('click', () => dialog.close());
    dialog.addEventListener('close', () => {
      pendingForm = null;
      opener?.focus();
    });
    accept?.addEventListener('click', () => {
      if (!pendingForm) return;
      const form = pendingForm;
      form.dataset.confirmed = 'true';
      dialog.close();
      form.requestSubmit(opener);
      delete form.dataset.confirmed;
    });
  }

  // Authorized Ctrl+K / Cmd+K Command Palette (indexes only current user's visible sidebar & actions)
  const palette = document.getElementById('command-palette');
  const cmdOpen = document.getElementById('cmd-open');
  const cmdInput = document.getElementById('cmd-input');
  const cmdResults = document.getElementById('cmd-results');
  if (palette && cmdInput && cmdResults) {
    // Light-dismiss fallback for browsers without native dialog closedby="any"
    if (!('closedBy' in HTMLDialogElement.prototype)) {
      const outside = (e, el) => {
        const r = el.getBoundingClientRect();
        return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom;
      };
      let pressedOutside = false;
      palette.addEventListener('pointerdown', e => { pressedOutside = outside(e, palette); });
      palette.addEventListener('pointerup', e => { if (pressedOutside && outside(e, palette)) palette.close(); });
    }

    const fold = s => (s || '').toLocaleLowerCase('tr-TR').normalize('NFD').replace(/[\u0300-\u036f]/g, '');

    function collectItems() {
      const seen = new Set();
      const items = [];
      for (const a of sidebar.querySelectorAll('nav a[href]')) {
        const url = a.getAttribute('href');
        const label = a.textContent.trim();
        if (!url || !label || seen.has(url)) continue;
        seen.add(url);
        const group = a.closest('details')?.querySelector('summary')?.textContent.trim() || 'Çalışma alanı';
        items.push({ label, group, url, search: fold(`${label} ${group}`) });
      }
      for (const a of document.querySelectorAll('.page-actions a.btn[href]')) {
        const url = a.getAttribute('href');
        const label = a.textContent.trim();
        if (!url || !label || seen.has(url)) continue;
        seen.add(url);
        items.push({ label, group: 'Bu sayfa', url, search: fold(`${label} Bu sayfa`) });
      }
      return items;
    }

    let allItems = [];
    let filtered = [];
    let activeIdx = 0;

    function renderResults() {
      cmdResults.textContent = '';
      if (!filtered.length) {
        const empty = document.createElement('p');
        empty.className = 'cmd-empty';
        empty.textContent = 'Eşleşen ekran bulunamadı.';
        cmdResults.appendChild(empty);
        return;
      }
      filtered.forEach((item, idx) => {
        const a = document.createElement('a');
        a.href = item.url;
        a.className = 'cmd-item' + (idx === activeIdx ? ' is-active' : '');
        a.setAttribute('role', 'option');
        a.setAttribute('aria-selected', idx === activeIdx ? 'true' : 'false');
        const title = document.createElement('span');
        title.textContent = item.label;
        const meta = document.createElement('small');
        meta.textContent = item.group;
        a.append(title, meta);
        a.addEventListener('pointerenter', () => {
          activeIdx = idx;
          syncActive();
        });
        cmdResults.appendChild(a);
      });
    }

    function syncActive() {
      const nodes = cmdResults.querySelectorAll('.cmd-item');
      nodes.forEach((node, idx) => {
        const active = idx === activeIdx;
        node.classList.toggle('is-active', active);
        node.setAttribute('aria-selected', active ? 'true' : 'false');
        if (active) node.scrollIntoView({ block: 'nearest' });
      });
    }

    function openPalette() {
      allItems = collectItems();
      cmdInput.value = '';
      filtered = allItems.slice(0, 14);
      activeIdx = 0;
      renderResults();
      if (!palette.open) palette.showModal();
      cmdInput.focus();
    }

    cmdOpen?.addEventListener('click', openPalette);
    palette.querySelector('[data-cmd-close]')?.addEventListener('click', () => palette.close());

    cmdInput.addEventListener('input', () => {
      const q = fold(cmdInput.value.trim());
      filtered = q ? allItems.filter(it => it.search.includes(q)).slice(0, 14) : allItems.slice(0, 14);
      activeIdx = 0;
      renderResults();
    });

    cmdInput.addEventListener('keydown', event => {
      if (event.key === 'Escape') {
        event.preventDefault();
        palette.close();
        return;
      }
      if (!filtered.length) return;
      if (event.key === 'ArrowDown') {
        event.preventDefault();
        activeIdx = (activeIdx + 1) % filtered.length;
        syncActive();
      } else if (event.key === 'ArrowUp') {
        event.preventDefault();
        activeIdx = (activeIdx - 1 + filtered.length) % filtered.length;
        syncActive();
      } else if (event.key === 'Enter') {
        event.preventDefault();
        const chosen = filtered[activeIdx];
        if (chosen) {
          palette.close();
          window.location.assign(chosen.url);
        }
      }
    });

    document.addEventListener('keydown', event => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault();
        if (palette.open) palette.close();
        else openPalette();
      }
    });
  }
  // Smoothly focus, highlight and open header theme selector from "Tema tercihini değiştir" link
  document.addEventListener('click', event => {
    const trigger = event.target.closest('a[href="#theme"]');
    if (!trigger) return;
    const select = document.getElementById('theme');
    if (!select) return;
    event.preventDefault();
    const wrap = select.closest('.theme');
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    window.scrollTo({ top: 0, behavior: reduced ? 'auto' : 'smooth' });
    select.focus({ preventScroll: true });
    if (wrap) {
      wrap.classList.remove('is-highlighted');
      void wrap.offsetWidth;
      wrap.classList.add('is-highlighted');
      clearTimeout(wrap._hlTimer);
      wrap._hlTimer = setTimeout(() => wrap.classList.remove('is-highlighted'), 1800);
    }
    try { select.showPicker?.(); } catch {}
  });
})();

// Keep the original links for keyboard navigation, modifiers and secondary actions.
for (const row of document.querySelectorAll('.work-list tbody tr, .panels div.rowline')) {
  const link = row.querySelector('a[href]');
  if (!link || link.origin !== location.origin) continue;
  row.classList.add('clickable');
  row.addEventListener('click', event => {
    if (event.target.closest('a, button, input, select, textarea, label, summary') ||
        event.ctrlKey || event.metaKey || event.shiftKey || event.altKey ||
        window.getSelection().toString()) return;
    link.click();
  });
}

// Procedural miniature pixel landscapes in balanced studio/nature tones (Palet A — non-purple).
const landscapes = [
  ['#7FA9B8', '#FFF3C4', '#4B7B8C', '#2E5563', '#18323D'],
  ['#D99B72', '#FFE8B6', '#B36E52', '#70443B', '#302022'],
  ['#88B296', '#F4F1C9', '#4E856B', '#2F5E4E', '#18362D'],
  ['#8AA1B8', '#E2F0FA', '#57708A', '#34475C', '#1A2433'],
  ['#B8A88A', '#FFF2CC', '#8A785D', '#594D3D', '#2B251E'],
];
for (const canvas of document.querySelectorAll('canvas[data-cover]')) {
  const id = canvas.dataset.cover.match(/[a-f0-9]{8}-/i)?.[0];
  const seed = parseInt(id, 16) || 0;
  const colors = landscapes[seed % landscapes.length];
  canvas.width = 36;
  canvas.height = 30;
  const ctx = canvas.getContext('2d');
  function pixel(x, y, w, h, color) {
    ctx.fillStyle = colors[color];
    ctx.fillRect(x, y, w, h);
  }
  pixel(0, 0, 36, 30, 0);
  const sun = 7 + seed % 22;
  pixel(sun - 3, 4, 6, 8, 1);
  pixel(sun - 4, 5, 8, 6, 1);
  pixel(3, 9, 9, 1, 1);
  pixel(24, 7, 8, 1, 1);
  for (let layer = 2; layer <= 4; layer++) {
    for (let x = 0; x < 36; x++) {
      const ridge = Math.sin(x / 6 + layer * 3 + seed) * 5 + Math.cos(x / 3) * 2;
      pixel(x, Math.round(4 + layer * 5 + ridge), 1, 25, layer);
    }
  }
  for (const x of [3, 8, 30, 34]) {
    const y = 14 + (seed + x) % 8;
    pixel(x, y, 1, 16, 4);
    pixel(x - 1, y + 3, 3, 5, 4);
    pixel(x - 2, y + 6, 5, 4, 4);
  }
}
