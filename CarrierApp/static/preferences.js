(async () => {
  const button = document.querySelector('#device');
  const status = document.querySelector('#push-status');
  if (!button) return;
  if (!window.isSecureContext || !('serviceWorker' in navigator) ||
      !('PushManager' in window) || !('Notification' in window)) {
    status.textContent = 'Push requires a supported browser on HTTPS or localhost.';
    return;
  }
  const request = async (action, subscription) => {
    const data = subscription.toJSON();
    const response = await fetch(button.dataset.url, {
      method: 'POST',
      body: new URLSearchParams({action, endpoint: data.endpoint, keys: JSON.stringify(data.keys),
        csrfmiddlewaretoken: document.querySelector('[name=csrfmiddlewaretoken]').value})
    });
    if (!response.ok) throw new Error('Registration failed');
    return (await response.json()).enabled;
  };
  try {
    await navigator.serviceWorker.register(button.dataset.worker);
    const registration = await navigator.serviceWorker.ready;
    const manager = registration.pushManager;
    let subscription = await manager.getSubscription();
    let enabled = subscription && await request('status', subscription);
    function refresh() {
      button.disabled = false;
      button.textContent = enabled ? 'Disable on this browser' : 'Enable on this browser';
      status.textContent = enabled ? 'Push is on for this browser.' :
        'Use a personal device. Alerts can appear even after you sign out.';
    }
    refresh();
    button.onclick = async () => {
      button.disabled = true;
      try {
        if (enabled) {
          enabled = await request('remove', subscription);
          await subscription.unsubscribe();
          subscription = null;
        } else {
          if (await Notification.requestPermission() !== 'granted') {
            status.textContent = 'Allow notifications in browser settings to enable push.';
            return;
          }
          if (subscription) await subscription.unsubscribe();
          subscription = await manager.subscribe({
            userVisibleOnly: true, applicationServerKey: button.dataset.key
          });
          enabled = await request('enable', subscription);
        }
        refresh();
      } catch {
        status.textContent = 'Could not update push. Check your browser permissions and reload.';
      } finally { button.disabled = false; }
    };
  } catch {
    status.textContent = 'Push is unavailable in this browser. Try reloading in a supported browser.';
  }
})();
