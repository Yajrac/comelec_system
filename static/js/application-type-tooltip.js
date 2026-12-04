/* Full application name on hover/focus, placed on the page (not inside the scrolling table) so it
 * never adds a scrollbar or pushes the table header out of view. Below the badge, or above it near the
 * bottom of the window. Rows are re-rendered by the live search, so events are delegated. */
(() => {
  const GAP = 7;

  function place(summary) {
    const badge = summary.querySelector('.application-badge');
    const tip = summary.querySelector('.application-type-tooltip');
    if (!badge || !tip) return;
    tip.classList.add('is-floating');
    const box = badge.getBoundingClientRect();
    const height = tip.offsetHeight;
    const width = tip.offsetWidth;
    const below = box.bottom + GAP;
    const top = below + height > window.innerHeight - 8 ? Math.max(8, box.top - GAP - height) : below;
    const left = Math.min(Math.max(8, box.left), window.innerWidth - width - 8);
    tip.style.top = `${top}px`;
    tip.style.left = `${left}px`;
  }

  function hide(summary) {
    summary.querySelector('.application-type-tooltip')?.classList.remove('is-floating');
  }

  const summaryOf = event => event.target.closest?.('.application-type-summary');
  document.addEventListener('mouseover', event => { const s = summaryOf(event); if (s) place(s); });
  document.addEventListener('focusin', event => { const s = summaryOf(event); if (s) place(s); });
  document.addEventListener('mouseout', event => {
    const s = summaryOf(event);
    if (s && !s.contains(event.relatedTarget)) hide(s);
  });
  document.addEventListener('focusout', event => { const s = summaryOf(event); if (s) hide(s); });
  // The table or window moved: drop any open tooltip rather than leave it floating in the wrong place.
  window.addEventListener('scroll', () => document.querySelectorAll('.application-type-tooltip.is-floating')
    .forEach(tip => tip.classList.remove('is-floating')), true);
})();
