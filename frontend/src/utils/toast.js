export function showToast(message, type = 'info', duration = 3500) {
  window.dispatchEvent(new CustomEvent('toast', { detail: { message, type, duration } }))
}
