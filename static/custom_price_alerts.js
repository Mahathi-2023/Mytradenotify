function toggleCustomPriceAlertForm() {
  const form = document.getElementById('customPriceAlertForm');
  if (!form) return;
  form.classList.toggle('hidden');
  if (!form.classList.contains('hidden')) {
    const selected = typeof getSelectedInstrument === 'function' ? getSelectedInstrument() : null;
    if (selected) {
      document.getElementById('customPriceAlertSymbol').value = selected.symbol;
      document.getElementById('customPriceAlertName').value = selected.name;
      document.getElementById('customPriceAlertInstrumentType').value = selected.instrument_type;
    }
  }
}

async function loadCustomPriceAlerts(country) {
  try {
    const instrumentType = document.getElementById('customPriceAlertFilter')?.value || '';
    const response = await fetch(`/api/custom-price-alerts?country=${encodeURIComponent(country)}&instrument_type=${encodeURIComponent(instrumentType)}`, {redirect:'follow'});
    const data = await response.json();
    if (!response.ok || !data.success) {
      document.getElementById('customPriceAlertStatus').textContent = data.message || 'Unable to load custom price-target alerts.';
      return;
    }
    const rows = Array.isArray(data.alerts) ? data.alerts : [];
    const tbody = document.querySelector('#customPriceAlertTable tbody');
    if (tbody) {
      tbody.innerHTML = rows.length ? rows.map((item) => `<tr>
        <td>${escapeHtml(item.instrument_type)}</td>
        <td>${escapeHtml(item.symbol)}</td>
        <td>${escapeHtml(item.name || item.symbol)}</td>
        <td>${escapeHtml(item.condition === 'above' ? 'Above' : 'Below')}</td>
        <td>${escapeHtml(Number(item.target_price).toFixed(2))}</td>
        <td>${item.enabled ? 'Enabled' : 'Disabled'}</td>
        <td><button type="button" class="portfolio-remove" onclick="removeCustomPriceAlert('${escapeHtml(item.id)}')">Remove</button></td>
      </tr>`).join('') : '<tr><td colspan="7"><div class="portfolio-empty">No custom price-target alerts for this country.</div></td></tr>';
    }
  } catch (error) {
    document.getElementById('customPriceAlertStatus').textContent = 'Unable to load custom price-target alerts.';
  }
}

async function saveCustomPriceAlert(event) {
  event.preventDefault();
  const country = document.getElementById('country')?.value || 'US';
  const payload = {
    country,
    instrument_type: document.getElementById('customPriceAlertInstrumentType').value,
    symbol: document.getElementById('customPriceAlertSymbol').value,
    name: document.getElementById('customPriceAlertName').value,
    condition: document.getElementById('customPriceAlertCondition').value,
    target_price: document.getElementById('customPriceAlertTargetPrice').value,
    enabled: true,
  };
  const response = await fetch('/api/custom-price-alerts', {
    method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload)
  });
  const data = await response.json();
  document.getElementById('customPriceAlertStatus').textContent = data.message || 'Custom price-target alert saved.';
  if (data.success) {
    event.target.reset();
    event.target.classList.add('hidden');
    await loadCustomPriceAlerts(country);
  }
}

async function removeCustomPriceAlert(alertId) {
  if (!alertId) return;
  const country = document.getElementById('country')?.value || 'US';
  const response = await fetch('/api/custom-price-alerts', {
    method: 'DELETE', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({id: alertId})
  });
  const data = await response.json();
  document.getElementById('customPriceAlertStatus').textContent = data.message || 'Custom price-target alert removed.';
  if (data.success) await loadCustomPriceAlerts(country);
}
