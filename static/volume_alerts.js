function toggleVolumeAlertForm() {
  const form = document.getElementById('volumeAlertForm');
  if (!form) return;
  form.classList.toggle('hidden');
  if (!form.classList.contains('hidden')) {
    const selected = typeof getSelectedInstrument === 'function' ? getSelectedInstrument() : null;
    if (selected) {
      document.getElementById('volumeAlertSymbol').value = selected.symbol;
      document.getElementById('volumeAlertName').value = selected.name;
      document.getElementById('volumeAlertInstrumentType').value = selected.instrument_type;
    }
  }
}

async function loadVolumeAlerts(country) {
  try {
    const instrumentType = document.getElementById('volumeAlertFilter')?.value || '';
    const response = await fetch(`/api/volume-alerts?country=${encodeURIComponent(country)}&instrument_type=${encodeURIComponent(instrumentType)}`, {redirect:'follow'});
    const data = await response.json();
    if (!response.ok || !data.success) {
      document.getElementById('volumeAlertStatus').textContent = data.message || 'Unable to load volume alerts.';
      return;
    }
    const rows = Array.isArray(data.alerts) ? data.alerts : [];
    const tbody = document.querySelector('#volumeAlertTable tbody');
    if (tbody) {
      tbody.innerHTML = rows.length ? rows.map((item) => `<tr>
        <td>${escapeHtml(item.instrument_type)}</td>
        <td>${escapeHtml(item.symbol)}</td>
        <td>${escapeHtml(item.name || item.symbol)}</td>
        <td>${escapeHtml(item.multiplier)}x recent average volume</td>
        <td>${item.enabled ? 'Enabled' : 'Disabled'}</td>
        <td><button type="button" class="portfolio-remove" onclick="removeVolumeAlert('${escapeHtml(item.id)}')">Remove</button></td>
      </tr>`).join('') : '<tr><td colspan="6"><div class="portfolio-empty">No volume-spike alerts for this country.</div></td></tr>';
    }
  } catch (error) {
    document.getElementById('volumeAlertStatus').textContent = 'Unable to load volume alerts.';
  }
}

async function saveVolumeAlert(event) {
  event.preventDefault();
  const country = document.getElementById('country')?.value || 'US';
  const payload = {
    country,
    instrument_type: document.getElementById('volumeAlertInstrumentType').value,
    symbol: document.getElementById('volumeAlertSymbol').value,
    name: document.getElementById('volumeAlertName').value,
    multiplier: document.getElementById('volumeAlertMultiplier').value,
    enabled: true,
  };
  const response = await fetch('/api/volume-alerts', {
    method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload)
  });
  const data = await response.json();
  document.getElementById('volumeAlertStatus').textContent = data.message || 'Volume alert saved.';
  if (data.success) {
    event.target.reset();
    document.getElementById('volumeAlertMultiplier').value = '2';
    event.target.classList.add('hidden');
    await loadVolumeAlerts(country);
  }
}

async function removeVolumeAlert(alertId) {
  if (!alertId) return;
  const country = document.getElementById('country')?.value || 'US';
  const response = await fetch('/api/volume-alerts', {
    method: 'DELETE', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({id: alertId})
  });
  const data = await response.json();
  document.getElementById('volumeAlertStatus').textContent = data.message || 'Volume alert removed.';
  if (data.success) await loadVolumeAlerts(country);
}

function updateVolumeAlertInstrument() {}
