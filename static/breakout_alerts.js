function toggleBreakoutAlertForm() {
  const form = document.getElementById('breakoutAlertForm');
  if (!form) return;
  form.classList.toggle('hidden');
  if (!form.classList.contains('hidden')) {
    const selected = typeof getSelectedInstrument === 'function' ? getSelectedInstrument() : null;
    if (selected) {
      document.getElementById('breakoutAlertSymbol').value = selected.symbol;
      document.getElementById('breakoutAlertName').value = selected.name;
      document.getElementById('breakoutAlertInstrumentType').value = selected.instrument_type;
    }
  }
}

async function loadBreakoutAlerts(country) {
  try {
    const instrumentType = document.getElementById('breakoutAlertFilter')?.value || '';
    const response = await fetch(`/api/breakout-alerts?country=${encodeURIComponent(country)}&instrument_type=${encodeURIComponent(instrumentType)}`, {redirect:'follow'});
    const data = await response.json();
    if (!response.ok || !data.success) {
      document.getElementById('breakoutAlertStatus').textContent = data.message || 'Unable to load breakout alerts.';
      return;
    }
    const rows = Array.isArray(data.alerts) ? data.alerts : [];
    const tbody = document.querySelector('#breakoutAlertTable tbody');
    if (tbody) {
      tbody.innerHTML = rows.length ? rows.map((item) => `<tr>
        <td>${escapeHtml(item.instrument_type)}</td>
        <td>${escapeHtml(item.symbol)}</td>
        <td>${escapeHtml(item.name || item.symbol)}</td>
        <td>${escapeHtml(item.direction === 'up' ? 'Upward' : item.direction === 'down' ? 'Downward' : 'Up or down')}</td>
        <td>${item.enabled ? 'Enabled' : 'Disabled'}</td>
        <td><button type="button" class="portfolio-remove" onclick="removeBreakoutAlert('${escapeHtml(item.id)}')">Remove</button></td>
      </tr>`).join('') : '<tr><td colspan="6"><div class="portfolio-empty">No 30-day breakout alerts for this country.</div></td></tr>';
    }
  } catch (error) {
    document.getElementById('breakoutAlertStatus').textContent = 'Unable to load breakout alerts.';
  }
}

async function saveBreakoutAlert(event) {
  event.preventDefault();
  const country = document.getElementById('country')?.value || 'US';
  const payload = {
    country,
    instrument_type: document.getElementById('breakoutAlertInstrumentType').value,
    symbol: document.getElementById('breakoutAlertSymbol').value,
    name: document.getElementById('breakoutAlertName').value,
    direction: document.getElementById('breakoutAlertDirection').value,
    enabled: true,
  };
  const response = await fetch('/api/breakout-alerts', {
    method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload)
  });
  const data = await response.json();
  document.getElementById('breakoutAlertStatus').textContent = data.message || 'Breakout alert saved.';
  if (data.success) {
    event.target.reset();
    event.target.classList.add('hidden');
    await loadBreakoutAlerts(country);
  }
}

async function removeBreakoutAlert(alertId) {
  if (!alertId) return;
  const country = document.getElementById('country')?.value || 'US';
  const response = await fetch('/api/breakout-alerts', {
    method: 'DELETE', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({id: alertId})
  });
  const data = await response.json();
  document.getElementById('breakoutAlertStatus').textContent = data.message || 'Breakout alert removed.';
  if (data.success) await loadBreakoutAlerts(country);
}
