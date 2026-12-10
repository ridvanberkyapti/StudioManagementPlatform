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
