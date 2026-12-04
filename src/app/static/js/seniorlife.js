document.addEventListener('DOMContentLoaded', () => {
  if (window.lucide) window.lucide.createIcons();
  const errorSummary = document.querySelector('.notice-error[tabindex]');
  if (errorSummary) errorSummary.focus();
});
