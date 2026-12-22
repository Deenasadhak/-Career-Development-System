self.addEventListener('push', event => {
  event.waitUntil(self.registration.showNotification('Career roadmap reminders', {
    body: 'Open My roadmaps to review your pending tasks.',
    tag: 'career-roadmap'
  }));
});
self.addEventListener('notificationclick', event => {
  event.notification.close();
  event.waitUntil(self.clients.openWindow("{% url 'roadmaps' %}"));
});
