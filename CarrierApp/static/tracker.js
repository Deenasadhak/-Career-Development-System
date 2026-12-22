// Replace only the changed plan. The assessment report and AI response stay intact.
document.addEventListener('submit', async event => {
  const form = event.target;
  const panel = form.closest('[data-tracker]');
  if (!panel) return;
  event.preventDefault();
  if (panel.hasAttribute('aria-busy')) return;
  const button = form.querySelector('button');
  const step = button.dataset.step;
  const data = new FormData(form);
  const position = button.getBoundingClientRect().top;
  panel.setAttribute('aria-busy','true');
  panel.querySelectorAll('button').forEach(b => b.disabled = true);
  try {
    const response = await fetch(form.action, {
      method:'POST', body:data, headers:{'X-Requested-With':'XMLHttpRequest'}
    });
    if (!response.ok || response.redirected) throw Error();
    const doc = new DOMParser().parseFromString(await response.text(),'text/html');
    const next = doc.querySelector('[data-tracker]');
    if (!next || next.dataset.tracker !== panel.dataset.tracker) throw Error();
    panel.replaceWith(next);
    const target = next.querySelector(step ? '[data-step="'+step+'"]' : '[data-step]');
    target.focus({preventScroll:true});
    if (step) window.scrollBy(0, target.getBoundingClientRect().top-position);
    const status = document.createElement('div');
    status.className = 'save-feedback';
    status.setAttribute('role','status');
    next.append(status);
    status.textContent = (step ? 'Saved · ' : 'Roadmap started · ') + next.querySelector('.track-head strong').textContent;
    setTimeout(()=>status.remove(),2300);
  } catch {
    panel.removeAttribute('aria-busy');
    panel.querySelectorAll('button').forEach(b => b.disabled = false);
    form.querySelector('[role=alert]')?.remove();
    const warning = document.createElement('p');
    warning.setAttribute('role','alert');
    warning.textContent = 'Could not confirm the change. Refresh to check your progress and try again.';
    form.append(warning);
  }
});