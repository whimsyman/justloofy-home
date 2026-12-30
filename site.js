const root = document.documentElement;
const layout = document.querySelectorAll('[data-layout]');
const music = document.querySelector('#music');
const track = document.querySelector('audio');

function save(key, value) {
  try {
    localStorage.setItem(key, value);
  } catch {
    // Preferences still work for this page if storage is disabled.
  }
}

function label(button, text) {
  button.title = text;
  button.setAttribute('aria-label', text);
}

function showLayout(view) {
  root.dataset.view = view;
  for (const button of layout) {
    button.setAttribute('aria-pressed', String(button.dataset.layout === view));
  }
}
for (const button of layout) {
  button.addEventListener('click', () => {
    showLayout(button.dataset.layout);
    save('view', root.dataset.view);
  });
}
showLayout(root.dataset.view || 'grid');

track.volume = 0.35;
music.addEventListener('click', async () => {
  if (!track.paused) {
    track.pause();
    return;
  }
  try {
    await track.play();
  } catch {
    label(music, 'Music unavailable. Try again');
    document.querySelector('#music-status').textContent = 'Unable to play music. Try again.';
  }
});
function showPlayback() {
  music.setAttribute('aria-pressed', String(!track.paused));
  label(music, track.paused ? 'Play music • Lanterns' : 'Pause music • Lanterns');
  document.querySelector('#music-status').textContent = track.paused ? 'Music paused' : 'Playing Lanterns';
}
track.addEventListener('playing', showPlayback);
track.addEventListener('pause', showPlayback);
document.querySelector('#music').hidden = false;
document.querySelector('.view').hidden = false;
document.querySelector('#year').textContent = new Date().getFullYear();

const gallery = document.querySelector('.projects');
const projects = Array.from(gallery.children);
const sort = document.querySelector('#order');
const count = document.querySelector('#count');
const search = document.querySelector('#search');
const noResults = document.querySelector('#no-results');
const searchStatus = document.querySelector('#search-status');
function filterProjects() {
  const query = search.value.trim().toLowerCase();
  let visible = 0;
  for (const card of projects) {
    card.hidden = !card.querySelector('.caption').textContent.toLowerCase().includes(query);
    if (!card.hidden) visible++;
  }
  count.textContent = visible;
  noResults.hidden = visible !== 0;
  searchStatus.textContent = visible === 1 ? '1 project' : visible + ' projects';
}
search.parentElement.hidden = false;
search.addEventListener('input', filterProjects);
document.querySelector('#clear-search').addEventListener('click', () => {
  search.value = '';
  filterProjects();
  search.focus();
});
filterProjects();
count.hidden = false;

// Automatically discovered sites appear ahead of Steven's featured picks.
const sequence = ['send', 'sdc', 'mods', 'supercomputing', 'xenon', 'scl', 'aeris', 'sheets', 'capflare', 'orbit'];
function rank(card) {
  const domain = card.querySelector('a').hostname;
  return sequence.indexOf(domain.replace(/\.justloofy\.dev$/, ''));
}
let stopPreviews;
function sortProjects() {
  const ordered = [...projects];
  if (sort.value === 'featured') ordered.sort((a, b) => rank(a) - rank(b));
  if (sort.value === 'name') {
    ordered.sort((a, b) => a.querySelector('h3').textContent.localeCompare(b.querySelector('h3').textContent));
  }
  // Moving a frame between DOM nodes restarts its navigation.
  stopPreviews?.();
  gallery.replaceChildren(...ordered);
  stopPreviews = watchPreviews();
}
sort.addEventListener('change', sortProjects);
sort.parentElement.hidden = false;
sortProjects();

// Keep the local snapshot underneath until the actual site has finished loading.
function watchPreviews() {
  if (!window.IntersectionObserver || !window.ResizeObserver || navigator.connection?.saveData) return;
  const active = new Map();
  const resize = new ResizeObserver(entries => {
    for (const { target, contentRect } of entries) {
      const width = target.querySelector('img').getAttribute('width');
      target.style.setProperty('--scale', contentRect.width / Number(width));
    }
  });
  function release(box) {
    active.get(box)?.pending?.abort();
    active.delete(box);
    resize.unobserve(box);
    box.querySelectorAll('.live-view').forEach(view => view.remove());
    box.classList.remove('live');
  }
  const visible = new IntersectionObserver(entries => {
    for (const { target: box, isIntersecting } of entries) {
      if (!isIntersecting) {
        release(box);
      } else if (!active.has(box)) {
        const state = {};
        active.set(box, state);
        resize.observe(box);
        refreshPreview(box, state);
      }
    }
  }, { rootMargin: '120px 0px' });
  for (const box of gallery.querySelectorAll('.preview:not([data-poster=""])')) visible.observe(box);
  function checkVisible() {
    if (!document.hidden) active.forEach((state, box) => refreshPreview(box, state));
  }
  const clock = setInterval(checkVisible, 60000);
  document.addEventListener('visibilitychange', checkVisible);
  return () => {
    clearInterval(clock);
    document.removeEventListener('visibilitychange', checkVisible);
    visible.disconnect();
    resize.disconnect();
    for (const box of active.keys()) release(box);
  };
}

async function refreshPreview(box, state) {
  if (state.pending || document.hidden) return;
  const link = box.closest('a');
  const poster = box.dataset.poster;
  const url = new URL(poster || link.href);
  if (url.protocol !== 'https:' || url.origin === location.origin) return;
  const controller = new AbortController();
  state.pending = controller;
  const timeout = setTimeout(() => controller.abort(), 20000);
  let view;
  try {
    // A lightweight deployment check keeps an open gallery up to date without
    // periodically reloading every application or resetting its animations.
    const response = await fetch(url, {
      method: 'HEAD', signal: controller.signal, cache: 'no-store',
      credentials: 'omit', redirect: 'error', referrerPolicy: 'no-referrer'
    });
    const type = response.headers.get('Content-Type') || '';
    if (!response.ok || !(poster ? type.startsWith('image/') : /text\/html|application\/xhtml/i.test(type))) return;
    const version = response.headers.get('Last-Modified') || response.headers.get('ETag')
      || String(Math.floor(Date.now() / 600000));
    if (version === state.version) return;
    url.searchParams.set('preview', Date.parse(version) || version);
    const market = url.hostname === 'capflare.justloofy.dev';
    view = document.createElement(poster ? 'img' : 'iframe');
    view.className = 'live-view';
    view.setAttribute('aria-hidden', 'true');
    view.referrerPolicy = 'no-referrer';
    view.inert = true;
    if (poster) {
      view.alt = '';
    } else {
      const snapshot = box.querySelector('img');
      view.width = snapshot.getAttribute('width');
      view.height = snapshot.getAttribute('height');
      view.title = link.querySelector('h3').textContent.trim() + ' preview';
      view.tabIndex = -1;
      view.credentialless = true;
      view.sandbox = market ? 'allow-scripts allow-same-origin' : 'allow-scripts';
      view.allow = "autoplay 'none'";
    }
    await new Promise((resolve, reject) => {
      controller.signal.addEventListener('abort', reject, { once: true });
      view.onerror = reject;
      // Give the client apps a moment to render. Capflare also fetches a market feed.
      view.onload = () => setTimeout(resolve, poster ? 0 : market ? 5000 : 600);
      view.src = url.href;
      box.append(view);
    });
    if (controller.signal.aborted) return;
    state.current?.remove();
    state.current = view;
    state.version = version;
    view.classList.add('ready');
    box.classList.add('live');
  } catch {
    // A slow or unavailable project leaves its previous preview in place.
    view?.remove();
  } finally {
    if (view) view.onload = view.onerror = null;
    clearTimeout(timeout);
    state.pending = null;
  }
}
