// Day and night, shared by every page. The choice is saved in this browser.
(() => {
  const root = document.documentElement;
  const button = document.querySelector('#theme');
  if (!button) return;
  function show() {
    const night = root.dataset.theme === 'night';
    const text = night ? 'Switch to day theme' : 'Switch to night theme';
    button.querySelector('use').setAttribute('href', night ? '#sun' : '#moon');
    button.title = text;
    button.setAttribute('aria-label', text);
    document.querySelector('meta[name="theme-color"]').content = night ? '#1b2944' : '#ffffff';
  }
  button.addEventListener('click', () => {
    root.dataset.theme = root.dataset.theme === 'day' ? 'night' : 'day';
    show();
    try {
      localStorage.setItem('theme', root.dataset.theme);
    } catch {
      // The choice still works for this page if storage is disabled.
    }
  });
  show();
  button.closest('.controls').hidden = false;

  const menu = document.querySelector('#menu');
  const nav = document.querySelector('#navigation');
  const close = () => menu.setAttribute('aria-expanded', 'false');
  menu.addEventListener('click', () => {
    const open = menu.getAttribute('aria-expanded') === 'true';
    menu.setAttribute('aria-expanded', String(!open));
    if (!open) nav.querySelector('a').focus({ preventScroll: true });
  });
  function closeOutside(event) {
    if (menu.getAttribute('aria-expanded') === 'true' && !event.target.closest('.masthead')) close();
  }
  nav.addEventListener('click', close);
  document.querySelector('.brand').addEventListener('click', close);
  document.addEventListener('focusin', closeOutside);
  document.addEventListener('click', closeOutside);
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && menu.getAttribute('aria-expanded') === 'true') {
      close();
      menu.focus();
    }
  });
})();
