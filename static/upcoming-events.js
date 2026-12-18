let upcomingEventsRequestSequence = 0;

function formatUpcomingEventDate(value) {
  const date = new Date(`${value}T00:00:00`);
  if (Number.isNaN(date.getTime())) return escapeHtml(value);
  return escapeHtml(date.toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' }));
}

function renderUpcomingEventsCalendar(data) {
  const calendar = document.getElementById('upcomingEventsCalendar');
  if (!calendar) return;
  const events = Array.isArray(data.events) ? data.events : [];
  let html = '';
  if (events.length) {
    const grouped = new Map();
    events.forEach(event => {
      if (!grouped.has(event.date)) grouped.set(event.date, []);
      grouped.get(event.date).push(event);
    });
    html = [...grouped.entries()].map(([day, dayEvents]) => `
      <section class="upcoming-events-day">
        <h4>${formatUpcomingEventDate(day)}</h4>
        <ul>${dayEvents.map(event => {
          const dateRange = event.date_window_end && event.date_window_end !== day
            ? ` (${formatUpcomingEventDate(day)} – ${formatUpcomingEventDate(event.date_window_end)})` : '';
          return `<li><strong>${escapeHtml(event.label)}</strong>${dateRange} · ${escapeHtml(event.name || event.symbol)} (${escapeHtml(event.symbol)})</li>`;
        }).join('')}</ul>
      </section>`).join('');
  } else {
    html = `<p>${escapeHtml(data.message || 'No upcoming events were found.')}</p>`;
  }
  if (data.truncated) {
    html += `<p class="company-note">Showing events for the first 25 of ${Number(data.tracked_count) || 0} tracked instruments.</p>`;
  }
  calendar.innerHTML = html;
  calendar.classList.remove('hidden');
}

async function loadUpcomingEventsCalendar() {
  const button = document.getElementById('upcomingEventsButton');
  const calendar = document.getElementById('upcomingEventsCalendar');
  const country = document.getElementById('country')?.value || 'US';
  const requestSequence = ++upcomingEventsRequestSequence;
  if (button) {
    button.disabled = true;
    button.textContent = 'Loading events...';
  }
  if (calendar) {
    calendar.textContent = 'Loading upcoming events...';
    calendar.classList.remove('hidden');
  }
  try {
    const response = await fetch(`/api/upcoming-events?country=${encodeURIComponent(country)}`);
    const data = await response.json();
    if (!response.ok || !data.success) throw new Error(data.message || 'Unable to load upcoming events.');
    if (requestSequence !== upcomingEventsRequestSequence || country !== (document.getElementById('country')?.value || 'US')) return;
    renderUpcomingEventsCalendar(data);
    if (button) button.textContent = 'Refresh events calendar';
  } catch (error) {
    if (requestSequence !== upcomingEventsRequestSequence) return;
    if (calendar) {
      calendar.textContent = error.message || 'Unable to load upcoming events.';
      calendar.classList.remove('hidden');
    }
    if (button) button.textContent = 'Retry events calendar';
  } finally {
    if (requestSequence === upcomingEventsRequestSequence && button) button.disabled = false;
  }
}
