(() => {
  'use strict';
  const image = document.getElementById('slide-image');
  const stage = document.getElementById('slide-stage');
  const viewer = document.querySelector('.lecture-viewer');
  const previous = document.getElementById('previous');
  const next = document.getElementById('next');
  const select = document.getElementById('slide-select');
  const counter = document.getElementById('slide-counter');
  const title = document.getElementById('slide-title');
  const animations = document.getElementById('slide-animations');
  const animationToggle = document.getElementById('animation-toggle');
  const fullscreen = document.getElementById('fullscreen');
  const error = document.getElementById('load-error');
  let slides = [], index = 0, touchStart = null;
  let animationsPaused = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const animatedSlides = {
    22: [
      {src: 'media/sparse-rgb-reconstructions.mp4', x: 64, y: 318, w: 550, h: 275},
      {src: 'media/sparse-depth-reconstructions.mp4', x: 664, y: 318, w: 550, h: 275}
    ],
    26: [
      {src: 'media/blue-chair-slide17.mp4', x: 140, y: 213, w: 1000, h: 200},
      {src: 'media/peach-chair-slide17.mp4', x: 140, y: 418, w: 1000, h: 200}
    ]
  };
  function readHash() {
    const match = location.hash.match(/^#slide=(\d+)$/);
    return match ? Number(match[1]) - 1 : 0;
  }
  function updateAnimationButton() {
    animationToggle.textContent = animationsPaused ? 'Play animation' : 'Pause animation';
    animationToggle.setAttribute('aria-pressed', String(!animationsPaused));
  }
  function loadAnimations() {
    animations.querySelectorAll('video').forEach(video => { video.pause(); video.removeAttribute('src'); video.load(); });
    animations.replaceChildren();
    const clips = animatedSlides[index] || [];
    animationToggle.hidden = clips.length === 0;
    for (const clip of clips) {
      const video = document.createElement('video');
      video.src = clip.src;
      video.muted = true;
      video.loop = true;
      video.playsInline = true;
      video.preload = 'auto';
      video.style.cssText = `left:${clip.x / 12.8}%;top:${clip.y / 7.2}%;width:${clip.w / 12.8}%;height:${clip.h / 7.2}%;`;
      video.addEventListener('error', () => video.remove());
      animations.append(video);
      if (!animationsPaused) video.play().catch(() => {});
    }
    updateAnimationButton();
  }
  function showSlide(requested, updateHash = true) {
    if (!slides.length) return;
    index = Math.max(0, Math.min(slides.length - 1, Number(requested) || 0));
    const slide = slides[index];
    error.hidden = true;
    image.src = slide.src;
    image.alt = `Slide ${index + 1}: ${slide.title}`;
    title.textContent = slide.title;
    counter.textContent = `Slide ${index + 1} of ${slides.length}`;
    previous.disabled = index === 0;
    next.disabled = index === slides.length - 1;
    select.value = String(index);
    if (updateHash) history.replaceState(null, '', `#slide=${index + 1}`);
    loadAnimations();
    for (const adjacent of [index - 1, index + 1]) {
      if (slides[adjacent]) { const preload = new Image(); preload.src = slides[adjacent].src; }
    }
  }
  previous.addEventListener('click', () => showSlide(index - 1));
  next.addEventListener('click', () => showSlide(index + 1));
  select.addEventListener('change', () => showSlide(select.value));
  window.addEventListener('hashchange', () => showSlide(readHash(), false));
  document.addEventListener('keydown', event => {
    if (event.altKey || event.ctrlKey || event.metaKey || /INPUT|TEXTAREA|SELECT/.test(event.target.tagName)) return;
    const keys = {ArrowRight: index + 1, ArrowLeft: index - 1, PageDown: index + 1, PageUp: index - 1, Home: 0, End: slides.length - 1};
    if (Object.prototype.hasOwnProperty.call(keys, event.key)) { event.preventDefault(); showSlide(keys[event.key]); }
  });
  stage.addEventListener('touchstart', event => { touchStart = {x: event.changedTouches[0].screenX, y: event.changedTouches[0].screenY}; }, {passive: true});
  stage.addEventListener('touchend', event => {
    if (!touchStart) return;
    const dx = event.changedTouches[0].screenX - touchStart.x, dy = event.changedTouches[0].screenY - touchStart.y;
    if (Math.abs(dx) > 45 && Math.abs(dx) > Math.abs(dy) * 1.5) showSlide(index + (dx < 0 ? 1 : -1));
    touchStart = null;
  }, {passive: true});
  animationToggle.addEventListener('click', () => {
    animationsPaused = !animationsPaused;
    animations.querySelectorAll('video').forEach(video => animationsPaused ? video.pause() : video.play().catch(() => {}));
    updateAnimationButton();
  });
  if (!viewer.requestFullscreen) fullscreen.hidden = true;
  fullscreen.addEventListener('click', async () => {
    try { if (document.fullscreenElement) await document.exitFullscreen(); else await viewer.requestFullscreen(); } catch (_) {}
  });
  document.addEventListener('fullscreenchange', () => { fullscreen.textContent = document.fullscreenElement ? 'Exit fullscreen' : 'Fullscreen'; });
  image.addEventListener('error', () => { error.hidden = false; });
  document.getElementById('retry').addEventListener('click', () => showSlide(index));
  fetch('./slides.json').then(response => {
    if (!response.ok) throw new Error('Slides unavailable');
    return response.json();
  }).then(data => {
    slides = data;
    select.replaceChildren(...slides.map((slide, i) => { const option = document.createElement('option'); option.value = String(i); option.textContent = `${i + 1}. ${slide.title}`; return option; }));
    showSlide(readHash(), false);
  }).catch(() => { error.hidden = false; error.firstChild.textContent = 'The lecture could not load. Please reload the page. '; });
})();
