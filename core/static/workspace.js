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
    for (const menu of header.querySelectorAll('details[open]')) {
      if (!menu.contains(event.target)) menu.open = false;
    }
  });
  document.addEventListener('keydown', event => {
    if (event.key !== 'Escape' || document.querySelector('dialog[open]')) return;
    if (document.documentElement.classList.contains('mobile-open')) {
      closeMenu();
      toggle.focus();
    }
    for (const menu of header.querySelectorAll('details[open]')) {
      menu.open = false;
      menu.querySelector('summary').focus();
    }
  });

  const dialog = document.getElementById('confirmation');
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
  dialog.querySelector('[data-cancel]').addEventListener('click', () => dialog.close());
  dialog.addEventListener('close', () => {
    pendingForm = null;
    opener?.focus();
  });
  accept.addEventListener('click', () => {
    if (!pendingForm) return;
    const form = pendingForm;
    form.dataset.confirmed = 'true';
    dialog.close();
    form.requestSubmit(opener);
    delete form.dataset.confirmed;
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


// A miniature, deterministic landscape identifies the same project across views.
const landscapes = [
  ['#a49ce8', '#eedaff', '#8371c7', '#554a91', '#302d58'],
  ['#8acdd7', '#fff3bd', '#65a9b9', '#347986', '#1e475c'],
  ['#f2ac8d', '#ffecb2', '#d07979', '#8c4d6b', '#4a315b'],
  ['#8db4e3', '#e2f6ff', '#6386b8', '#435b92', '#202f59'],
  ['#b2d6a7', '#fff1b2', '#7eb692', '#478680', '#214b55']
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
