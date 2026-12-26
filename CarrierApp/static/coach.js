const quickAnswers = new Map([
  ['Where do I start after Class 12?', 'Think of two activities you enjoy. Try the career interests assessment, then use Course finder with just your stream. Pick two courses, check their subjects and compare the colleges offering them. What did you enjoy most at school?'],
  ['How do I compare college costs?', 'In Colleges, choose a district and enter your course. Select two or three colleges and press Compare. Add travel, accommodation, equipment and exam fees. Verify the total with each college before applying.'],
  ['How do I choose my area of interest?', 'Leave All interests selected at first. Choose your stream and press Find courses. Look at the job roles under each degree and choose two you’d like to try. You can narrow the list later.'],
  ['How do I apply for admission?', 'Check the current university prospectus for required subjects, entrance exams and dates. Gather the listed documents, apply through the official portal, save the receipt and track allotment dates under Reminders.'],
  ['Compare BCA and B.Sc Computer Science', 'BCA often emphasises application development. B.Sc Computer Science often gives more time to maths, algorithms and computing theory. Both can lead to software work. Compare the actual syllabus, projects and subject requirements at each college. Which subjects did you study?']
]);
const panel = document.querySelector('#guide-chat');
if (panel) {
  const openChat = document.querySelector('.ask-guide');
  const strip = document.querySelector('.guide-strip');
  if (strip) strip.append(openChat);
  openChat.hidden = false;
  const resizeChat = () => {
    if (!panel.open || !window.visualViewport) return;
    const viewport = window.visualViewport;
    if (viewport.scale !== 1) return;
    panel.style.setProperty('--chat-height', viewport.height + 'px');
    panel.style.setProperty('--chat-top', viewport.offsetTop + 'px');
  };
  window.visualViewport?.addEventListener('resize', resizeChat);
  window.visualViewport?.addEventListener('scroll', resizeChat);
  openChat.onclick = () => { panel.showModal(); resizeChat(); };
  panel.querySelector('[data-dismiss]').onclick = () => panel.close();
}
for (const coach of document.querySelectorAll('[data-coach]')) {
  const log = coach.querySelector('.conversation');
  const action = coach.querySelector('button:not([type])');
  const report = coach.querySelector('[name=report]');
  const field = coach.querySelector('textarea');
  const turns = [];
  const scroll = coach.querySelector('.chat-scroll');
  const stop = coach.querySelector('[data-stop]');
  const clear = coach.querySelector('[data-clear]');
  let controller;
  if (stop) stop.onclick = () => controller?.abort();
  if (clear) clear.onclick = () => {
    controller?.abort();
    turns.length = 0;
    log.replaceChildren();
    field.value = '';
    field.focus();
  };
  field?.addEventListener('keydown', e => {
    if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
      e.preventDefault();
      coach.requestSubmit();
    }
  });
  for (const shortcut of coach.querySelectorAll('[data-prompt]')) {
    shortcut.onclick = () => {
      if (action.disabled) return;
      field.value = shortcut.textContent;
      if (quickAnswers.has(field.value)) coach.requestSubmit();
      else field.focus();
    };
  }
  function bubble(content, style) {
    const line = document.createElement('p');
    line.textContent = content;
    line.className = style;
    log.appendChild(line);
    return line;
  }
  async function requestAnswer(body, answer, question, signal, attempt=0) {
    const res = await fetch(coach.action, {method:'POST',body,signal});
    if (res.status === 429) {
      answer.textContent = 'Please wait one minute before trying again.';
      if (field && !field.value) field.value = question;
      return;
    }
    if (!res.ok || res.redirected) throw Error();
    if (res.status === 202) {
      const data = await res.json();
      if (data.partial) answer.textContent = 'Local AI · ' + data.partial + ' …';
      if (!attempt && !data.partial) {
        answer.textContent = (data.summary ? 'Guide · ' + data.summary + '\n\n' : '') +
          'The local AI is working in the background. You can keep asking questions.';
      }
      if (attempt >= 84) {
        answer.textContent = 'The local AI could not finish. Try a shorter question or use Course finder.';
        return;
      }
      body.delete('refresh');
      body.set('poll','yes');
      const timer = setTimeout(() => {
        if (signal.aborted || !answer.isConnected) return;
        requestAnswer(body, answer, question, signal, attempt+1).catch(() => {
          answer.textContent = 'Could not retrieve the explanation. Please retry.';
        });
      }, 3000);
      signal.addEventListener('abort', () => clearTimeout(timer), {once:true});
      return;
    }
    const text = await res.text();
    if (!answer.isConnected) return;
    if (!text.trim()) throw Error();
    const follow = scroll && scroll.scrollHeight - scroll.scrollTop - scroll.clientHeight < 65;
    answer.textContent = text.replaceAll('**','');
    if (!report) {
      const prior = turns.findLast(pair => pair[0] === question);
      if (prior) prior[1] = text;
      else turns.push([question, text]);
    }
    if (follow) scroll.scrollTop = scroll.scrollHeight;
  }
  async function send(body, question, detail=false) {
    controller = new AbortController();
    if (detail) body.set('detail', 'yes');
    if (stop) stop.hidden = false;
    action.disabled = true;
    const answer = bubble(detail || report ? 'Checking your career information…' : 'Looking up your question…', 'reply');
    if (scroll) scroll.scrollTop = scroll.scrollHeight;
    try {
      await requestAnswer(body, answer, question, controller.signal);
    } catch (error) {
      answer.textContent = error.name === 'AbortError' ? 'Response stopped.' : 'Could not connect. Please try again.';
      if (field && !field.value && error.name !== 'AbortError') field.value = question;
    } finally {
      action.disabled = false;
      if (stop) stop.hidden = true;
    }
  }
  function offerDetail(body, question) {
    if (document.body.dataset.demo) return;
    log.querySelector('[data-deeper]')?.remove();
    const button = document.createElement('button');
    button.type = 'button';
    button.dataset.deeper = 'yes';
    button.className = 'alt';
    button.textContent = 'Explain with AI →';
    button.onclick = () => {
      if (action.disabled) return;
      button.remove();
      send(body, question, true);
    };
    log.appendChild(button);
    if (scroll) scroll.scrollTop = scroll.scrollHeight;
  }
  coach.onsubmit = async event => {
    event.preventDefault();
    if (action.disabled) return;
    const body = new FormData(coach);
    const question = field?.value.trim();
    if (report) {
      if (log.childElementCount) body.append('refresh','yes');
      log.replaceChildren();
      return send(body, '', true);
    }
    if (!question) return;
    log.querySelector('[data-deeper]')?.remove();
    bubble(question, 'mine');
    field.value = '';
    for (const [q, a] of turns.slice(-2)) {
      body.append('previous', q);
      body.append('reply', a);
    }
    const quick = quickAnswers.get(question);
    if (quick) {
      bubble('Quick guide · ' + quick, 'reply');
      turns.push([question, quick]);
    } else {
      await send(body, question);
    }
    if (log.lastElementChild?.textContent.startsWith('Quick guide ·')) offerDetail(body, question);
  };
  if (report?.dataset.complete === '8') coach.requestSubmit();
}


const compare = document.querySelector('#compare');
if (compare) {
  const schools = [...document.querySelectorAll('.school')];
  const fields = ['university','subject','budget'].map(id=>document.getElementById(id));
  let comparing = false;
  const form = document.querySelector('#directory');
  const normalize = value => value.toLowerCase().replace(/[^a-z0-9]/g, '');
  function filterSchools(){
    const [uni,subject,fee] = fields.map(el=>el.value.trim().toLowerCase());
    const selected = [];
    for(const school of schools){
      const box = school.querySelector('.compare-school');
      const rows = [...school.querySelectorAll('[data-fee]')];
      let count = 0;
      for(const row of rows){
        const cost = Number(row.dataset.fee.replaceAll(',',''));
        const matches = normalize(row.dataset.name + ' ' + row.dataset.stream).includes(normalize(subject));
        row.hidden = !matches || (!!fee && !(cost > 0 && cost <= Number(fee)));
        if(!row.hidden) count++;
      }
      const visible = count > 0 && school.dataset.university.toLowerCase().includes(uni);
      if(!visible) box.checked = false;
      if(box.checked) selected.push(box);
      school.hidden = !visible || (comparing && !box.checked);
      school.querySelector('summary').textContent = count + (count === 1 ? ' course' : ' courses');
      school.querySelector('details').open = comparing || !!(subject || fee || form.elements.course);
    }
    for(const box of document.querySelectorAll('.compare-school')){
      box.disabled = comparing || (!box.checked && selected.length >= 3);
    }
    compare.textContent = comparing ? 'Back to results' : 'Compare (' + selected.length + '/3)';
    compare.disabled = selected.length < 2 && !comparing;
    for(const el of form.elements) el.disabled = comparing;
    const total = schools.filter(s=>!s.hidden).length;
    document.getElementById('shown').textContent = total;
    document.getElementById('no-results').hidden = total > 0 || !schools.length;
  }
  fields.forEach(el=>el.oninput=filterSchools);
  schools.forEach(s=>s.querySelector('.compare-school').onchange=filterSchools);
  compare.onclick=()=>{comparing=!comparing; filterSchools()};
  filterSchools();
  window.addEventListener('pageshow', filterSchools);
}
