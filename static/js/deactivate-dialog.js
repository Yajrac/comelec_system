/* Reason, notes and typed confirmation before deactivating a voter registration. */
(() => {
  const dialog = document.getElementById('deactivateVoterDialog');
  if (!dialog || dialog.dataset.ready) return;
  dialog.dataset.ready = '1';
  const summary = document.getElementById('deactivateVoterSummary');
  const reason = document.getElementById('deactivateVoterReason');
  const notes = document.getElementById('deactivateVoterNotes');
  const input = document.getElementById('deactivateVoterConfirm');
  const submit = document.getElementById('deactivateVoterSubmit');
  const cancel = document.getElementById('deactivateVoterCancel');
  const WORD = 'DEACTIVATE';
  let activeForm = null;
  let returnFocus = null;

  const ready = () => { submit.disabled = !reason.value || input.value.trim() !== WORD; };

  function open(form) {
    activeForm = form;
    returnFocus = document.activeElement;
    summary.textContent = `${form.dataset.applicant}: the registration will be deactivated.`;
    reason.value = ''; notes.value = ''; input.value = '';
    ready();
    dialog.showModal();
    reason.focus();
  }

  function close() {
    dialog.close();
    activeForm = null;
    if (returnFocus?.isConnected) returnFocus.focus({ preventScroll: true });
  }

  reason.addEventListener('change', ready);
  input.addEventListener('input', ready);
  input.addEventListener('keydown', event => {
    if (event.key === 'Enter') { event.preventDefault(); if (!submit.disabled) submit.click(); }
  });
  submit.addEventListener('click', () => {
    if (!activeForm || submit.disabled) return;
    const form = activeForm;
    form.elements.reason.value = reason.value;
    form.elements.notes.value = notes.value;
    form.elements.confirm_text.value = WORD;
    submit.disabled = true;
    submit.textContent = 'Deactivating…';
    form.submit();
  });
  cancel.addEventListener('click', close);
  dialog.addEventListener('cancel', event => { event.preventDefault(); close(); });

  // Rows are re-rendered by the live search, so listen on the document.
  document.addEventListener('submit', event => {
    const form = event.target.closest('form[data-deactivate-voter]');
    if (!form || form.elements.confirm_text.value === WORD) return;
    event.preventDefault();
    event.stopImmediatePropagation();
    open(form);
  }, true);
})();
