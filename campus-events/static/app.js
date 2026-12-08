// Ask before destructive actions; block accidental double submits.
document.querySelectorAll('form[method="post"]').forEach(form => {
  form.addEventListener('submit', e => {
    if (form.dataset.confirm && !confirm(form.dataset.confirm)) return e.preventDefault();
    const pw = form.elements.password, again = form.elements.confirm;
    if (pw && again && pw.value !== again.value) { alert('Passwords do not match.'); return e.preventDefault(); }
    form.querySelectorAll('button').forEach(b => b.disabled = true);
  });
});
