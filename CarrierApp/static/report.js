const dateLabel=document.querySelector('.report-head small');
dateLabel.textContent='Career assessment  /  '+new Intl.DateTimeFormat('en-GB',{day:'numeric',month:'short',year:'numeric'}).format(new Date());
document.querySelector('#print-report').addEventListener('click',()=>window.print());
let opened = [];
window.addEventListener('beforeprint',()=>{
  opened = Array.from(document.querySelectorAll('.report details:not([open])'));
  opened.forEach(el=>el.open=true);
});
window.addEventListener('afterprint',()=>opened.forEach(el=>el.open=false));
