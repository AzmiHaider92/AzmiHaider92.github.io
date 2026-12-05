const samplingBudgets = [1, 2, 4, 8, 16, 32];
for (const comparison of document.querySelectorAll('[data-comparison]')) {
  const budgetButtons = [...comparison.querySelectorAll('[data-steps]')];
  const samples = [...comparison.querySelectorAll('[data-samples]')];
  const budgetStatus = comparison.querySelector('[data-budget-status]');
  comparison.querySelector('.budget-controls').hidden = false;

  for (const button of budgetButtons) {
    button.addEventListener('click', () => {
      const steps = Number(button.dataset.steps);
      const row = samplingBudgets.indexOf(steps);
      const label = `${steps} sampling ${steps === 1 ? 'step' : 'steps'}`;
      for (const image of samples) {
        if (image.dataset.pattern) {
          image.src = image.dataset.pattern.replace('{steps}', String(steps));
        } else if (image.hasAttribute('data-sprite')) {
          image.style.transform = `translateY(-${row * 100 / samplingBudgets.length}%)`;
        }
        image.alt = `Four ${image.dataset.samples} ${comparison.dataset.comparison} posterior samples at ${label}.`;
      }
      for (const option of budgetButtons) {
        option.setAttribute('aria-pressed', String(option === button));
      }
      budgetStatus.textContent = `${steps} ${steps === 1 ? 'step = 1 network evaluation' : `steps = ${steps} network evaluations`} per sample. Results from the paper; four samples per model.`;
    });
  }
}

const copyButton = document.querySelector('.copy-button');
const bibtex = document.getElementById('bibtex-entry');
const copyStatus = document.getElementById('copy-status');
copyButton.hidden = false;
copyButton.addEventListener('click', async () => {
  try {
    await navigator.clipboard.writeText(bibtex.textContent);
    copyButton.textContent = 'Copied';
    copyStatus.textContent = 'BibTeX copied to clipboard.';
  } catch {
    const selection = window.getSelection();
    const range = document.createRange();
    range.selectNodeContents(bibtex);
    selection.removeAllRanges();
    selection.addRange(range);
    copyStatus.textContent = 'Citation selected. Press Ctrl+C or Command+C to copy.';
  }
});
