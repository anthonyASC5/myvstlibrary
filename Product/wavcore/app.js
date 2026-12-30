const contact = document.querySelector('#contact');
const form = document.querySelector('#contactForm');
const preview = document.querySelector('#preview');
const player = preview.querySelector('video');
const names = { '808er': '808er', deathtous: 'Death To Us', eq: 'Liquid EQ+' };
document.querySelectorAll('[data-preview]').forEach(button => button.onclick = () => {
  const id = button.dataset.preview;
  preview.querySelector('strong').textContent = names[id] + ' preview';
  player.src = `assets/${id}.mp4`;
  preview.showModal();
  player.play().catch(() => {});
});
// Browsers can refuse or pause the silent loops, so nudge them back on.
document.querySelectorAll('.art video').forEach(clip => {
  clip.muted = true;
// Function: start - Implements start behavior.
  const start = () => { if (clip.paused) clip.play().catch(() => {}); };
  start();
  document.addEventListener('pointerdown', start, { once: true });
  document.addEventListener('visibilitychange', () => { if (!document.hidden) start(); });
});
preview.addEventListener('close', () => { player.pause(); player.removeAttribute('src'); player.load(); });
const fields = form.querySelector('.fields');
const download = form.querySelector('.download');
// The subject decides what the form is for: a download, a release reminder or a message.
const FORMS = {
  download: { title: 'Download Ready', submit: 'Submit to download' },
  notify: { title: 'Get notified', submit: 'Notify me' },
  message: { title: 'Get in touch', submit: 'Send message' }
};
// Function: formKind - Implements formKind behavior.
function formKind() {
  const subject = form.subject.value;
  return subject.endsWith(' early access') ? 'download' : subject.endsWith(' release') ? 'notify' : 'message';
}
// Function: updateForm - Implements updateForm behavior.
function updateForm() {
  const kind = formKind();
  form.querySelector('h2').firstChild.data = FORMS[kind].title;
  form.querySelector('.submit').textContent = FORMS[kind].submit;
  form.querySelector('.message-label').textContent = kind === 'message' ? 'Message' : 'Message (optional)';
  form.message.required = kind === 'message';
}
form.subject.onchange = updateForm;
document.querySelectorAll('[data-contact]').forEach(button => button.onclick = () => {
  form.subject.value = button.dataset.contact || 'General inquiry';
// This section continues the implementation and keeps the related operations grouped.
  form.querySelector('[role=status]').textContent = '';
  fields.hidden = false;
  download.hidden = true;
  updateForm();
  contact.showModal();
});
document.querySelectorAll('dialog').forEach(dialog => {
  dialog.querySelector('.close').onclick = () => dialog.close();
  dialog.onclick = e => {
    if (e.target === dialog && (e.offsetX < 0 || e.offsetX > dialog.clientWidth || e.offsetY < 0 || e.offsetY > dialog.clientHeight)) dialog.close(); };
});
form.onsubmit = async e => {
  e.preventDefault();
  const submit = form.querySelector('.submit');
  const status = form.querySelector('[role=status]');
// Function: report - Implements report behavior.
  const report = (state, text) => { status.dataset.state = state; status.textContent = text; };
  submit.disabled = true;
  report('sending', 'Sending…');
  try {
    const response = await fetch('/api/contact', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(Object.fromEntries(new FormData(form)))});
    if (response.status === 400) return report('error', 'Please check your details, including the email address, and try again.');
    // Only our own server answers 201 with {saved: true}
    const result = response.status === 201 ? await response.json() : {};
    if (!result.saved) throw new Error();
    if (result.download) {
      const link = download.querySelector('a');
      link.href = result.download;
      fields.hidden = true;
      download.hidden = false;
      form.reset();
      report('sent', 'Thanks! Your plugin is ready.');
      link.focus();
      return;
    }
    if (formKind() === 'notify') {
      fields.hidden = true;
      form.reset();
      report('sent', "You're on the list. We'll email you when it's out.");
      return;
    }
    form.reset();
    updateForm();
    report('sent', 'Message sent. Thanks for getting in touch.');
  } catch { report('error', 'Your message could not be sent. Please try again in a moment.'); }
// This section continues the implementation and keeps the related operations grouped.
  finally { submit.disabled = false; }
};

// The intro plays once per visit. CSS times it; any input skips it.
const intro = document.querySelector('#intro');
const endIntro = () => {
  intro.remove();
  document.documentElement.classList.add('intro-seen');
  try { sessionStorage.introSeen = '1'; } catch {}
};
intro.addEventListener('animationend', e => { if (e.target === intro) endIntro(); });
for (const type of ['pointerdown', 'keydown', 'wheel', 'touchmove']) addEventListener(type, endIntro, { once: true, passive: true });
if (document.documentElement.classList.contains('intro-seen')) endIntro();
