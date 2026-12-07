/* Copy a registration reference from the admin tables (rows are re-rendered by searches, so delegate). */
(() => {
  async function copy(text) {
    try { await navigator.clipboard.writeText(text); return true; } catch { /* older browser or no permission */ }
    const area = Object.assign(document.createElement('textarea'), { value: text });
    area.setAttribute('readonly', '');
    area.style.position = 'fixed'; area.style.opacity = '0';
    document.body.append(area);
    area.select();
    const done = document.execCommand?.('copy');
    area.remove();
    return Boolean(done);
  }

  document.addEventListener('click', async event => {
    const button = event.target.closest('.reference-copy[data-copy]');
    if (!button) return;
    event.preventDefault();
    const icon = button.querySelector('i');
    const copied = await copy(button.dataset.copy);
    button.title = copied ? 'Copied' : 'Could not copy';
    if (icon) icon.className = copied ? 'bi bi-check2' : 'bi bi-x';
    setTimeout(() => {
      button.title = 'Copy reference';
      if (icon) icon.className = 'bi bi-clipboard';
    }, 1500);
  });
})();
