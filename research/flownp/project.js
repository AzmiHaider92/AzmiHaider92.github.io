const budgetButtons = [...document.querySelectorAll('[data-steps]')];
const flowSamples = document.getElementById('flownp-samples');
const directSamples = document.getElementById('dflownp-samples');
const budgetStatus = document.getElementById('budget-status');

document.querySelector('.budget-controls').hidden = false;
for (const button of budgetButtons) {
  button.addEventListener('click', () => {
    const steps = button.dataset.steps;
    const label = `${steps} sampling ${steps === '1' ? 'step' : 'steps'}`;
    flowSamples.src = `./figures/flownp-${steps}.webp`;
    directSamples.src = `./figures/dflownp-${steps}.webp`;
    flowSamples.alt = `Four FlowNP posterior samples at ${label}.`;
    directSamples.alt = `Four D-FlowNP posterior samples at ${label}.`;
    for (const option of budgetButtons) {
      option.setAttribute('aria-pressed', String(option === button));
    }
    budgetStatus.textContent = `${steps} ${steps === '1' ? 'step = 1 network evaluation' : `steps = ${steps} network evaluations`} per sample. Results from the paper; four samples per model.`;
  });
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
