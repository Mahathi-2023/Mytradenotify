function toggleRsiAlertForm() {
  const form = document.getElementById('rsiAlertForm');
  if (!form) return;
  form.classList.toggle('hidden');
  if (!form.classList.contains('hidden')) {
    const selected = typeof getSelectedInstrument === 'function' ? getSelectedInstrument() : null;
    if (selected) {
      document.getElementById('rsiAlertSymbol').value = selected.symbol;
      document.getElementById('rsiAlertName').value = selected.name;
      document.getElementById('rsiAlertInstrumentType').value = selected.instrument_type;
    }
  }
}

async function loadRsiAlerts(country) {
  try {
    const instrumentType = document.getElementById('rsiAlertFilter')?.value || '';
    const response = await fetch(`/api/rsi-alerts?country=${encodeURIComponent(country)}&instrument_type=${encodeURIComponent(instrumentType)}`, {redirect:'follow'});
    const data = await response.json();
    if (!response.ok || !data.success) {
      document.getElementById('rsiAlertStatus').textContent = data.message || 'Unable to load RSI alerts.';
      return;
    }
    const rows = Array.isArray(data.alerts) ? data.alerts : [];
    const tbody = document.querySelector('#rsiAlertTable tbody');
    if (tbody) {
      tbody.innerHTML = rows.length ? rows.map((item) => `<tr>
        <td>${escapeHtml(item.instrument_type)}</td>
        <td>${escapeHtml(item.symbol)}</td>
        <td>${escapeHtml(item.name || item.symbol)}</td>
        <td>${escapeHtml(item.condition === 'above' ? 'Above' : 'Below')}</td>
        <td>${escapeHtml(Number(item.threshold).toFixed(2))}</td>
        <td>${item.enabled ? 'Enabled' : 'Disabled'}</td>
        <td><button type="button" class="portfolio-remove" onclick="removeRsiAlert('${escapeHtml(item.id)}')">Remove</button></td>
      </tr>`).join('') : '<tr><td colspan="7"><div class="portfolio-empty">No RSI alerts for this country.</div></td></tr>';
    }
  } catch (error) {
    document.getElementById('rsiAlertStatus').textContent = 'Unable to load RSI alerts.';
  }
}

async function saveRsiAlert(event) {
  event.preventDefault();
  const country = document.getElementById('country')?.value || 'US';
  const payload = {
    country,
    instrument_type: document.getElementById('rsiAlertInstrumentType').value,
    symbol: document.getElementById('rsiAlertSymbol').value,
    name: document.getElementById('rsiAlertName').value,
    condition: document.getElementById('rsiAlertCondition').value,
    threshold: document.getElementById('rsiAlertThreshold').value,
    enabled: true,
  };
  const response = await fetch('/api/rsi-alerts', {
    method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload)
  });
  const data = await response.json();
  document.getElementById('rsiAlertStatus').textContent = data.message || 'RSI alert saved.';
  if (data.success) {
    event.target.reset();
    event.target.classList.add('hidden');
    await loadRsiAlerts(country);
  }
}

async function removeRsiAlert(alertId) {
  if (!alertId) return;
  const country = document.getElementById('country')?.value || 'US';
  const response = await fetch('/api/rsi-alerts', {
    method: 'DELETE', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({id: alertId})
  });
  const data = await response.json();
  document.getElementById('rsiAlertStatus').textContent = data.message || 'RSI alert removed.';
  if (data.success) await loadRsiAlerts(country);
}
