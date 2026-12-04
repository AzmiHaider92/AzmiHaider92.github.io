const viewer = document.querySelector('.photo-viewer');
const photos = Array.from(document.querySelectorAll('.photo-grid a'));
const image = document.querySelector('.viewer-image');
const caption = document.querySelector('.viewer-caption');
let current = 0;
let opener;
function show(index) {
  current = (index + photos.length) % photos.length;
  const source = photos[current].querySelector('img');
  image.src = photos[current].href;
  image.alt = source.alt;
  caption.textContent = source.alt;
}
if (viewer && typeof viewer.showModal === 'function') {
  photos.forEach((photo, index) => photo.addEventListener('click', event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    opener = photo;
    show(index);
    viewer.showModal();
  }));
  document.querySelector('[data-close]').addEventListener('click', () => viewer.close());
  document.querySelector('[data-previous]').addEventListener('click', () => show(current - 1));
  document.querySelector('[data-next]').addEventListener('click', () => show(current + 1));
  viewer.addEventListener('keydown', event => {
    if (event.key === 'ArrowRight') { event.preventDefault(); show(current + 1); }
    if (event.key === 'ArrowLeft') { event.preventDefault(); show(current - 1); }
  });
  viewer.addEventListener('click', event => {
    if (event.target === viewer) {
      const rect = viewer.getBoundingClientRect();
      if (event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom) viewer.close();
    }
  });
  viewer.addEventListener('close', () => opener?.focus());
}

const grid = document.querySelector('.photo-grid');
const additions = document.querySelector('.photo-grid-additions');
if (grid && additions) {
  const originals = Array.from(grid.children);
  const added = Array.from(additions.children);
  let previousWidth = 0;
  let pendingLayout;

  function arrangePhotos() {
    previousWidth = grid.getBoundingClientRect().width;
    // Measure the original balanced columns before attaching any new photos.
    grid.classList.remove('photo-grid--fixed');
    grid.replaceChildren(...originals);
    const groups = new Map();
    originals.forEach(figure => {
      const left = Math.round(figure.getBoundingClientRect().left);
      if (!groups.has(left)) groups.set(left, []);
      groups.get(left).push(figure);
    });
    const columns = Array.from(groups.values(), figures => {
      const column = document.createElement('div');
      column.className = 'photo-column';
      column.append(...figures);
      return column;
    });
    grid.classList.add('photo-grid--fixed');
    grid.replaceChildren(...columns);
    additions.hidden = true;
    added.forEach(figure => {
      const shortest = columns.reduce((a, b) =>
        a.getBoundingClientRect().height <= b.getBoundingClientRect().height ? a : b);
      shortest.append(figure);
    });
  }

  function scheduleLayout() {
    cancelAnimationFrame(pendingLayout);
    pendingLayout = requestAnimationFrame(arrangePhotos);
  }

  arrangePhotos();
  if (typeof ResizeObserver === 'function') {
    new ResizeObserver(() => {
      if (Math.abs(grid.getBoundingClientRect().width - previousWidth) > 1) scheduleLayout();
    }).observe(grid);
  } else {
    window.addEventListener('resize', scheduleLayout);
  }
}
