function toggleYearWeekAlertForm() {
  const form = document.getElementById('yearWeekAlertForm');
  if (!form) return;
  form.classList.toggle('hidden');
  if (!form.classList.contains('hidden')) {
    const selected = typeof getSelectedInstrument === 'function' ? getSelectedInstrument() : null;
    if (selected) {
      document.getElementById('yearWeekAlertSymbol').value = selected.symbol;
      document.getElementById('yearWeekAlertName').value = selected.name;
      document.getElementById('yearWeekAlertInstrumentType').value = selected.instrument_type;
    }
  }
}

async function loadYearWeekAlerts(country) {
  try {
    const instrumentType = document.getElementById('yearWeekAlertFilter')?.value || '';
    const response = await fetch(`/api/year-high-low-alerts?country=${encodeURIComponent(country)}&instrument_type=${encodeURIComponent(instrumentType)}`, {redirect:'follow'});
    const data = await response.json();
    if (!response.ok || !data.success) {
      document.getElementById('yearWeekAlertStatus').textContent = data.message || 'Unable to load 52-week alerts.';
      return;
    }
    const rows = Array.isArray(data.alerts) ? data.alerts : [];
    const tbody = document.querySelector('#yearWeekAlertTable tbody');
    if (tbody) {
      tbody.innerHTML = rows.length ? rows.map((item) => `<tr>
        <td>${escapeHtml(item.instrument_type)}</td>
        <td>${escapeHtml(item.symbol)}</td>
        <td>${escapeHtml(item.name || item.symbol)}</td>
        <td>${escapeHtml(item.direction === 'high' ? 'High only' : item.direction === 'low' ? 'Low only' : 'High or low')}</td>
        <td>${item.enabled ? 'Enabled' : 'Disabled'}</td>
        <td><button type="button" class="portfolio-remove" onclick="removeYearWeekAlert('${escapeHtml(item.id)}')">Remove</button></td>
      </tr>`).join('') : '<tr><td colspan="6"><div class="portfolio-empty">No 52-week high/low alerts for this country.</div></td></tr>';
    }
  } catch (error) {
    document.getElementById('yearWeekAlertStatus').textContent = 'Unable to load 52-week alerts.';
  }
}

async function saveYearWeekAlert(event) {
  event.preventDefault();
  const country = document.getElementById('country')?.value || 'US';
  const payload = {
    country,
    instrument_type: document.getElementById('yearWeekAlertInstrumentType').value,
    symbol: document.getElementById('yearWeekAlertSymbol').value,
    name: document.getElementById('yearWeekAlertName').value,
    direction: document.getElementById('yearWeekAlertDirection').value,
    enabled: true,
  };
  const response = await fetch('/api/year-high-low-alerts', {
    method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload)
  });
  const data = await response.json();
  document.getElementById('yearWeekAlertStatus').textContent = data.message || '52-week alert saved.';
  if (data.success) {
    event.target.reset();
    event.target.classList.add('hidden');
    await loadYearWeekAlerts(country);
  }
}

async function removeYearWeekAlert(alertId) {
  if (!alertId) return;
  const country = document.getElementById('country')?.value || 'US';
  const response = await fetch('/api/year-high-low-alerts', {
    method: 'DELETE', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({id: alertId})
  });
  const data = await response.json();
  document.getElementById('yearWeekAlertStatus').textContent = data.message || '52-week alert removed.';
  if (data.success) await loadYearWeekAlerts(country);
}
