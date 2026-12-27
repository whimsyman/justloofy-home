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
    document.querySelector('meta[name="theme-color"]').content = night ? '#241c38' : '#cdbaf6';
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
})();
