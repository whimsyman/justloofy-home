const root = document.documentElement;
const theme = document.querySelector('#theme');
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

function showTheme() {
  const night = root.dataset.theme === 'night';
  theme.querySelector('use').setAttribute('href', night ? '#sun' : '#moon');
  label(theme, night ? 'Switch to day theme' : 'Switch to night theme');
  document.querySelector('meta[name="theme-color"]').content = night ? '#101013' : '#faf9fc';
}

theme.addEventListener('click', () => {
  root.dataset.theme = root.dataset.theme === 'day' ? 'night' : 'day';
  showTheme();
  save('theme', root.dataset.theme);
});
showTheme();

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
document.querySelector('.controls').hidden = false;
document.querySelector('.view').hidden = false;
document.querySelector('#year').textContent = new Date().getFullYear();

const gallery = document.querySelector('.projects');
const projects = Array.from(gallery.children);
const sort = document.querySelector('#order');
const count = document.querySelector('#count');
count.textContent = projects.length;
count.hidden = false;

// Keep new additions first, then pair the current sites by visual variety.
const sequence = ['milo', 'xenon', 'sheets', 'aeris', 'mods', 'tidepool', 'capflare', 'orbit'];
function rank(card) {
  const domain = card.querySelector('a').hostname;
  return sequence.indexOf(domain.replace(/\.justloofy\.dev$/, ''));
}
function sortProjects() {
  const ordered = [...projects];
  if (sort.value === 'featured') ordered.sort((a, b) => rank(a) - rank(b));
  if (sort.value === 'name') {
    ordered.sort((a, b) => a.querySelector('h3').textContent.localeCompare(b.querySelector('h3').textContent));
  }
  gallery.replaceChildren(...ordered);
}
sort.addEventListener('change', sortProjects);
sort.parentElement.hidden = false;
sortProjects();
