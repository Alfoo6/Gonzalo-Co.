document.addEventListener('DOMContentLoaded', () => {
  if (window.lucide) window.lucide.createIcons();
  const errorSummary = document.querySelector('.notice-error[tabindex]');
  if (errorSummary) errorSummary.focus();
  showNextVisit();
});

async function showNextVisit() {
  const summary = document.getElementById('day-summary');
  const row = document.getElementById('day-visit');
  if (!summary || !row) return;
  try {
    // Reuse the patient's authorized health page, without a new endpoint or polling.
    const response = await fetch(summary.dataset.visitsUrl, { credentials: 'same-origin', cache: 'no-store' });
    if (!response.ok || response.redirected) return;
    const health = new DOMParser().parseFromString(await response.text(), 'text/html');
    const next = [...health.querySelectorAll('time[data-day-visit]')]
      .filter(time => time.dataset.visitStatus === 'SCHEDULED' && Date.parse(time.dateTime) > Date.now())
      .sort((a, b) => Date.parse(a.dateTime) - Date.parse(b.dateTime))[0];
    if (!next) return;
    row.querySelector('[data-visit-time]').textContent = next.textContent;
    row.hash = next.dataset.visitSection === 'medical-record' ? 'medical-record' : 'visit-requests';
    row.hidden = false;
    summary.hidden = false;
  } catch {
    // The optional preview must not interfere with navigation or form actions.
  }
}
