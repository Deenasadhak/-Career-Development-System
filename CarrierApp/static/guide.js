(() => {
  const tools = document.querySelector('.tools');
  if (tools) {
    document.addEventListener('click', e => {
      if (!tools.contains(e.target)) tools.open = false;
    });
    document.addEventListener('keydown', e => {
      if (e.key === 'Escape' && tools.open) {
        tools.open = false;
        tools.querySelector('summary').focus();
      }
    });
  }
  const choices = [...document.querySelectorAll('.choices-guide a')];
  if (!choices.length) return;
  function show(hash, focus = false) {
    const current = choices.find(a => a.hash === hash) || choices[0];
    for (const link of choices) {
      const panel = document.getElementById(link.hash.slice(1));
      panel.hidden = current !== link;
      link.removeAttribute('aria-current');
      if (!panel.hidden) {
        link.setAttribute('aria-current', 'step');
        if (focus) {
          panel.tabIndex = -1;
          panel.focus({preventScroll: true});
          if (matchMedia('(max-width: 760px)').matches) panel.scrollIntoView({block: 'start'});
        }
      }
    }
  }
  for (const link of choices) link.addEventListener('click', event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    history.replaceState(null, '', link.hash);
    show(link.hash, true);
  });
  window.addEventListener('hashchange', () => show(location.hash));
  show(location.hash);
})();
