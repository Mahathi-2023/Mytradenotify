function togglePercentageAlertForm() {
  const form = document.getElementById('percentageAlertForm');
  if (!form) return;
  form.classList.toggle('hidden');
  if (!form.classList.contains('hidden')) {
    const selected = typeof getSelectedInstrument === 'function' ? getSelectedInstrument() : null;
    if (selected) {
      document.getElementById('percentageAlertSymbol').value = selected.symbol;
      document.getElementById('percentageAlertName').value = selected.name;
      document.getElementById('percentageAlertInstrumentType').value = selected.instrument_type;
    }
  }
}

async function loadPercentageAlerts(country) {
  try {
    const instrumentType = document.getElementById('percentageAlertFilter')?.value || '';
    const response = await fetch(`/api/percentage-alerts?country=${encodeURIComponent(country)}&instrument_type=${encodeURIComponent(instrumentType)}`, {redirect: 'follow'});
    const data = await response.json();
    if (!response.ok || !data.success) {
      document.getElementById('percentageAlertStatus').textContent = data.message || 'Unable to load alerts.';
      return;
    }
    const rows = Array.isArray(data.alerts) ? data.alerts : [];
    const tbody = document.querySelector('#percentageAlertTable tbody');
    if (tbody) {
      tbody.innerHTML = rows.length ? rows.map((item) => `<tr>
        <td>${escapeHtml(item.instrument_type)}</td>
        <td>${escapeHtml(item.symbol)}</td>
        <td>${escapeHtml(item.name || item.symbol)}</td>
        <td>${escapeHtml(item.threshold)}%</td>
        <td>${escapeHtml(item.direction === 'gain' ? 'Gain' : item.direction === 'loss' ? 'Loss' : 'Gain or loss')}</td>
        <td>${item.enabled ? 'Enabled' : 'Disabled'}</td>
        <td><button type="button" class="portfolio-remove" onclick="removePercentageAlert('${escapeHtml(item.id)}')">Remove</button></td>
      </tr>`).join('') : '<tr><td colspan="7"><div class="portfolio-empty">No percentage-move alerts for this country.</div></td></tr>';
    }
  } catch (error) {
    document.getElementById('percentageAlertStatus').textContent = 'Unable to load alerts.';
  }
}

async function savePercentageAlert(event) {
  event.preventDefault();
  const country = document.getElementById('country')?.value || 'US';
  const payload = {
    country,
    instrument_type: document.getElementById('percentageAlertInstrumentType').value,
    symbol: document.getElementById('percentageAlertSymbol').value,
    name: document.getElementById('percentageAlertName').value,
    threshold: document.getElementById('percentageAlertThreshold').value,
    direction: document.getElementById('percentageAlertDirection').value,
    enabled: true,
  };
  const response = await fetch('/api/percentage-alerts', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(payload),
  });
  const data = await response.json();
  document.getElementById('percentageAlertStatus').textContent = data.message || 'Alert saved.';
  if (data.success) {
    event.target.reset();
    document.getElementById('percentageAlertThreshold').value = '5';
    event.target.classList.add('hidden');
    await loadPercentageAlerts(country);
  }
}

async function removePercentageAlert(alertId) {
  if (!alertId) return;
  const country = document.getElementById('country')?.value || 'US';
  const response = await fetch('/api/percentage-alerts', {
    method: 'DELETE',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({id: alertId}),
  });
  const data = await response.json();
  document.getElementById('percentageAlertStatus').textContent = data.message || 'Alert removed.';
  if (data.success) await loadPercentageAlerts(country);
}

function updatePercentageAlertInstrument() {}
