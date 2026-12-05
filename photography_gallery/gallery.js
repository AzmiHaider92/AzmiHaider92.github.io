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

// Row arrangement is exclusive to grids that explicitly opt in.
const grid = document.querySelector('.photo-grid[data-photo-layout="rows"]');
if (grid) {
  const figures = Array.from(grid.children);
  let lastColumnCount;
  function arrangeRows() {
    const count = window.matchMedia('(max-width: 32rem)').matches ? 1
      : window.matchMedia('(max-width: 50rem)').matches ? 2 : 3;
    if (count === lastColumnCount) return;
    lastColumnCount = count;
    const units = [];
    figures.forEach(figure => {
      const pair = figure.dataset.photoPair;
      const previous = units.at(-1);
      if (count > 1 && pair && previous?.[0].dataset.photoPair === pair) previous.push(figure);
      else units.push([figure]);
      const image = figure.querySelector('img');
      figure.style.setProperty('--photo-ratio', Number(image.getAttribute('width')) / Number(image.getAttribute('height')));
    });
    const rows = [];
    let row = [];
    function finishRow() {
      if (!row.length) return;
      // Avoid an isolated full-width photo at a row boundary.
      if (count > 1 && row.length === 1 && rows.length) rows.at(-1).push(...row);
      else rows.push(row);
      row = [];
    }
    units.forEach(unit => {
      if (row.length + unit.length > count) finishRow();
      row.push(...unit);
      if (row.length === count) finishRow();
    });
    finishRow();
    grid.replaceChildren(...rows.map(items => {
      const container = document.createElement('div');
      container.className = 'photo-row';
      container.append(...items);
      return container;
    }));
    grid.classList.add('photo-grid--rows');
  }
  arrangeRows();
  window.matchMedia('(max-width: 32rem)').addEventListener('change', arrangeRows);
  window.matchMedia('(max-width: 50rem)').addEventListener('change', arrangeRows);
}
