let chartState = null;
let stockChartRequestSequence=0;
let companyInfoRequestSequence=0;

function setStockDetailsMessage(message) {
  const target = document.getElementById('stockDetails');
  if (target) {
    target.innerHTML = message;
    target.classList.remove('hidden');
  }
}

function hideStockDetails() { document.getElementById('stockDetails')?.classList.add('hidden'); }
function hideStockChart() { stockChartRequestSequence++; document.getElementById('stockChartBox')?.classList.add('hidden'); }
function hideCompanyInfo() { companyInfoRequestSequence++; document.getElementById('companyInfoBox')?.classList.add('hidden'); }

function setCompanyInfo(data) {
  const box = document.getElementById('companyInfoBox');
  const grid = document.getElementById('companyInfoGrid');
  if (!box || !grid) return;
  box.classList.remove('hidden');
  grid.innerHTML = [
    ['Company', data.company_name || data.symbol],
    ['CEO', data.ceo], ['Sector', data.sector], ['Industry', data.industry],
    ['Country', data.country], ['Exchange', data.exchange], ['Currency', data.currency],
    ['Website', data.website], ['Market Cap', data.market_cap],
  ].map(([label, value]) => `<div><strong>${escapeHtml(label)}</strong><br>${escapeHtml(value || 'Not available')}</div>`).join('');
  if (data.business_summary) {
    grid.insertAdjacentHTML('beforeend', `<div class="company-summary"><strong>Business Summary</strong><br>${escapeHtml(data.business_summary)}</div>`);
  }
}

async function loadStockHistory(symbol) {
  const range = document.getElementById('chartRange')?.value || '1mo';
  const interval = document.getElementById('chartInterval')?.value || '1d';
  await showStockChart(symbol || getSelectedSymbol(), range, interval);
}

async function showStockChart(symbol, range = '1mo', interval = '1d') {
  if (!symbol) return;
  const box = document.getElementById('stockChartBox');
  const status = document.getElementById('stockChartStatus');
  if (box) box.classList.remove('hidden');
  if (status) status.textContent = 'Loading chart...';
  try {
    const sequence = ++stockChartRequestSequence;
    const country = document.getElementById('country')?.value || 'US';
    const response = await fetch(`/api/stock-history?symbol=${encodeURIComponent(symbol)}&period=${encodeURIComponent(range)}&interval=${encodeURIComponent(interval)}&country=${encodeURIComponent(country)}`, {headers: {'Accept': 'application/json'}, redirect: 'follow'});
    const data = await response.json();
    if (sequence !== stockChartRequestSequence || document.getElementById('country')?.value !== country || getSelectedSymbol() !== symbol) return;
    if (!response.ok || !data.success || !Array.isArray(data.points)) throw new Error(data.message || 'No chart data');
    chartState = data;
    renderStockChart(data.points);
    if (status) status.textContent = `${data.symbol} • ${data.period} • ${data.interval}`;
  } catch (error) {
    if (status) status.textContent = error.message || 'Unable to load chart.';
  }
}

function renderStockChart(points) {
  const svg = document.getElementById('stockChartSvg');
  const meta = document.getElementById('stockChartMeta');
  if (!svg || !points.length) return;
  const width = 900, height = 280, pad = 30;
  const closes = points.map(point => point.c);
  const min = Math.min(...closes), max = Math.max(...closes), range = max - min || 1;
  const coords = closes.map((value, index) => `${pad + index * (width - pad * 2) / Math.max(1, closes.length - 1)},${pad + (max - value) * (height - pad * 2) / range}`);
  svg.setAttribute('viewBox', `0 0 ${width} ${height}`);
  svg.innerHTML = `<polyline fill="none" stroke="#2563eb" stroke-width="3" points="${coords.join(' ')}"/>`;
  if (meta) meta.textContent = `${points.length} points • Range ${formatNumber(min)}–${formatNumber(max)}`;
}

async function loadCompanyInfo(symbol) {
  if (!symbol) return hideCompanyInfo();
  try {
    const sequence = ++companyInfoRequestSequence;
    const country = document.getElementById('country')?.value || 'US';
    const response = await fetch(`/api/stock-company-info?symbol=${encodeURIComponent(symbol)}&country=${encodeURIComponent(country)}`, {headers: {'Accept': 'application/json'}, redirect: 'follow'});
    const data = await response.json();
    if (sequence !== companyInfoRequestSequence || document.getElementById('country')?.value !== country || getSelectedSymbol() !== symbol) return;
    if (data.success) setCompanyInfo(data); else hideCompanyInfo();
  } catch (error) {
    hideCompanyInfo();
  }
}
