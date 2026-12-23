const modal = document.querySelector('dialog');
const film = modal.querySelector('video');
for (const button of document.querySelectorAll('[aria-haspopup="dialog"]')) {
  button.addEventListener('click', () => {
    if (!modal.showModal) { location.href = 'film.mp4'; return; }
    modal.showModal();
    if (film.ended) film.currentTime = 0;
    film.play().catch(() => film.focus());
  });
}
document.querySelector('#close').onclick = () => modal.close();
modal.addEventListener('click', event => { if (event.target === modal) modal.close(); });
modal.addEventListener('close', () => film.pause());
document.querySelector('#copy').onclick = async () => {
  const email = document.querySelector('#email');
  const feedback = document.querySelector('#feedback');
  try {
    await navigator.clipboard.writeText(email.textContent);
    feedback.textContent = 'Email address copied.';
  } catch {
    const range = document.createRange();
    range.selectNodeContents(email);
    const sel = window.getSelection();
    sel.removeAllRanges();
    sel.addRange(range);
    feedback.textContent = 'Address selected. Use Copy on your device.';
  }
};
