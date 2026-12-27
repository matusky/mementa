// Copies the one line, and lets the faces change through the years. It asks nothing on the internet.
'use strict';
const button = document.getElementById('copy'), line = document.getElementById('line');
button.addEventListener('click', async () => {
  try {
    await navigator.clipboard.writeText(line.textContent.trim());
    button.textContent = 'Copied';
  } catch {
    getSelection().selectAllChildren(line);
    button.textContent = 'Now press copy on your keyboard';
  }
  setTimeout(() => { button.textContent = 'Copy the line'; }, 2500);
});

const faces = [...document.querySelectorAll('.face')].map(e => ({ e, looks: JSON.parse(e.dataset.looks), at: +e.dataset.at })), box = document.getElementById('faces');
function next(f) {
  if (f.looks.length < 2 || f.e.matches(':hover,:focus-visible')) return;
  f.at = (f.at + 1) % f.looks.length;
  const [src, where, year, name] = f.looks[f.at], old = f.e.querySelectorAll('.cut'), now = document.createElement('span'), img = new Image();
  now.className = 'cut come'; img.alt = ''; img.style.cssText = where; img.src = src; now.append(img);
  const show = () => {
    f.e.querySelector('i').before(now); f.e.querySelector('i').textContent = year; f.e.querySelector('.tip').textContent = name;
    requestAnimationFrame(() => requestAnimationFrame(() => now.classList.remove('come')));
    setTimeout(() => old.forEach(o => o.remove()), 1100);
  };
  img.decode().then(show, () => {});
}
let seen = false, turn = 0;
new IntersectionObserver(l => { seen = l[l.length - 1].isIntersecting; }).observe(box);
if (!matchMedia('(prefers-reduced-motion: reduce)').matches) setInterval(() => {
  if (!seen || document.hidden) return;
  const here = faces.filter(f => { const r = f.e.getBoundingClientRect(); return f.looks.length > 1 && r.bottom > 0 && r.top < innerHeight; });
  if (here.length) next(here[turn++ % here.length]);
}, 1300);
