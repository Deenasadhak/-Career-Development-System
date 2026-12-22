const rail = document.querySelector('.fp-aside details');
if (rail) {
  const mobile = matchMedia('(max-width: 960px)');
  rail.open = !mobile.matches;
  mobile.addEventListener('change', () => { rail.open = !mobile.matches; });
}
const account = document.querySelector('.fp-account');
document.addEventListener('click', e => {
  if (account && !account.contains(e.target)) account.open = false;
});
document.addEventListener('keydown', e => {
  if (e.key === 'Escape' && account?.open) {
    account.open = false;
    account.querySelector('summary').focus();
  }
});
const filters = document.querySelector('#changelist-filter');
if (filters) {
  const button = document.createElement('button');
  button.type = 'button';
  button.className = 'fp-filters';
  button.textContent = 'Filters';
  button.setAttribute('aria-controls', filters.id);
  button.setAttribute('aria-expanded','false');
  filters.before(button);
  button.onclick = () => button.setAttribute('aria-expanded', filters.classList.toggle('fp-show'));
}

const search = document.querySelector('#searchbar');
if (search) {
  search.placeholder = 'Search records';
  search.setAttribute('aria-label','Search records');
}
for (const link of document.querySelectorAll('.breadcrumbs a')) {
  if (link.textContent.trim() === 'Carrierapp') link.textContent = 'Students & assessments';
  if (link.textContent.trim() === 'Core') link.textContent = 'Academic catalogue';
}
