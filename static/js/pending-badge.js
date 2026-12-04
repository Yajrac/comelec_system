/* Keep the "Applications" badge current without reloading: every 30 seconds while this tab is visible. */
(() => {
  const badges = document.querySelectorAll('[data-pending-badge]');
  const url = document.body.dataset.pendingUrl;
  if (!badges.length || !url) return;
  const EVERY = 30000;
  let timer = null;

  function show(count) {
    badges.forEach(badge => {
      badge.hidden = count < 1;
      badge.title = `${count} new application${count === 1 ? '' : 's'}`;
      badge.firstChild.textContent = count > 99 ? '99+' : String(count);
    });
  }

  async function refresh() {
    try {
      const response = await fetch(url, { credentials: 'same-origin', cache: 'no-store',
        headers: { Accept: 'application/json' } });
      if (!response.ok) return; // signed out or offline: keep the last number
      const data = await response.json();
      if (Number.isInteger(data.pending)) show(data.pending);
    } catch { /* network hiccup: try again next time */ }
  }

  function start() { stop(); timer = setInterval(refresh, EVERY); }
  function stop() { if (timer) clearInterval(timer); timer = null; }

  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible') { refresh(); start(); } else stop();
  });
  start();
})();
