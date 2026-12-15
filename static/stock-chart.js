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
    const selectedStock = document.getElementById('stockSymbol')?.value || '';
    const selectedEtf = document.getElementById('etfSymbol')?.value || '';
    if (sequence !== stockChartRequestSequence || document.getElementById('country')?.value !== country || (selectedStock !== symbol && selectedEtf !== symbol)) return;
    if (!response.ok || !data.success || !Array.isArray(data.points)) throw new Error(data.message || 'No chart data');
    chartState = data;
    renderStockChart(data.points);
    if (status) status.textContent = `${data.symbol} • ${data.period} • ${data.interval}`;
    appendCountryIndexComparison(document.getElementById('stockChartSvg'), data.points).catch(() => {});
  } catch (error) {
    if (status) status.textContent = error.message || 'Unable to load chart.';
  }
}

function renderStockChart(points) {
  const svg = document.getElementById('stockChartSvg');
  const meta = document.getElementById('stockChartMeta');
  if (!svg || !points.length) return;
  const chartType = document.getElementById('chartType')?.value || 'line';
  const width = 900, height = 280, pad = 30;
  const highs = points.map(point => point.h ?? point.c);
  const lows = points.map(point => point.l ?? point.c);
  const min = Math.min(...lows), max = Math.max(...highs), range = max - min || 1;
  const xStep = (width - pad * 2) / Math.max(1, points.length);
  const yFor = value => pad + (max - value) * (height - pad * 2) / range;
  svg.setAttribute('viewBox', `0 0 ${width} ${height}`);

  if (chartType === 'candlestick') {
    const candleWidth = Math.max(2, Math.min(12, xStep * 0.62));
    const elements = ['<g aria-label="Candlestick chart">'];
    points.forEach((point, index) => {
      const x = pad + xStep * (index + 0.5);
      const open = Number(point.o ?? point.c), close = Number(point.c);
      const high = Number(point.h ?? Math.max(open, close));
      const low = Number(point.l ?? Math.min(open, close));
      const rising = close >= open;
      const color = rising ? '#16a34a' : '#dc2626';
      const bodyTop = yFor(Math.max(open, close));
      const bodyBottom = yFor(Math.min(open, close));
      const bodyHeight = Math.max(1, bodyBottom - bodyTop);
      elements.push(`<line x1="${x}" y1="${yFor(high)}" x2="${x}" y2="${yFor(low)}" stroke="${color}" stroke-width="1.5"/>`);
      elements.push(`<rect x="${x - candleWidth / 2}" y="${bodyTop}" width="${candleWidth}" height="${bodyHeight}" fill="${color}" stroke="${color}"/>`);
    });
    elements.push('</g>');
    svg.innerHTML = elements.join('');
  } else {
    const closes = points.map(point => point.c);
    const coords = closes.map((value, index) => `${pad + index * (width - pad * 2) / Math.max(1, closes.length - 1)},${yFor(value)}`);
    svg.innerHTML = `<polyline fill="none" stroke="#2563eb" stroke-width="3" points="${coords.join(' ')}"/>`;
  }
  appendMovingAverageOverlays(svg, points, yFor, chartType, width, height, pad);
  appendVolumeAndVwapOverlays(svg, points, yFor, chartType, width, height, pad);
  appendBollingerBands(svg, points, yFor, chartType, width, pad);
  renderRsiPanel(points);
}

function calculateSimpleMovingAverage(points, period) {
  const closes = points.map(point => Number(point.c));
  const result = [];
  for (let index = 0; index < closes.length; index++) {
    if (index + 1 < period) { result.push(null); continue; }
    let sum = 0;
    for (let offset = index - period + 1; offset <= index; offset++) sum += closes[offset];
    result.push(sum / period);
  }
  return result;
}

function appendMovingAverageOverlays(svg, points, yFor, chartType, width, height, pad) {
  const overlays = [
    {id:'chartSma20', period:20, color:'#f59e0b', label:'SMA 20'},
    {id:'chartSma50', period:50, color:'#8b5cf6', label:'SMA 50'},
    {id:'chartSma200', period:200, color:'#ec4899', label:'SMA 200'},
  ];
  const xStep = (width - pad * 2) / Math.max(1, points.length);
  overlays.forEach(overlay => {
    const checkbox = document.getElementById(overlay.id);
    if (!checkbox?.checked) return;
    const values = calculateSimpleMovingAverage(points, overlay.period);
    const coords = values.map((value, index) => {
      if (value === null) return null;
      const x = chartType === 'candlestick'
        ? pad + xStep * (index + 0.5)
        : pad + index * (width - pad * 2) / Math.max(1, points.length - 1);
      return `${x},${yFor(value)}`;
    }).filter(Boolean);
    if (coords.length) svg.insertAdjacentHTML('beforeend', `<polyline aria-label="${overlay.label}" fill="none" stroke="${overlay.color}" stroke-width="2" points="${coords.join(' ')}"/>`);
  });
}

function calculateVwap(points) {
  let cumulativeVolume = 0;
  let cumulativeValue = 0;
  return points.map(point => {
    const volume = Number(point.v || 0);
    const typical = (Number(point.h || point.c) + Number(point.l || point.c) + Number(point.c)) / 3;
    cumulativeVolume += volume;
    cumulativeValue += typical * volume;
    return cumulativeVolume > 0 ? cumulativeValue / cumulativeVolume : Number(point.c);
  });
}

function appendVolumeAndVwapOverlays(svg, points, yFor, chartType, width, height, pad) {
  const xStep = (width - pad * 2) / Math.max(1, points.length);
  if (document.getElementById('chartVolume')?.checked) {
    const volumes = points.map(point => Number(point.v || 0));
    const maxVolume = Math.max(...volumes, 1);
    const baseline = height - 18;
    const barWidth = Math.max(1, Math.min(8, xStep * 0.55));
    volumes.forEach((volume, index) => {
      const x = chartType === 'candlestick'
        ? pad + xStep * (index + 0.5)
        : pad + index * (width - pad * 2) / Math.max(1, points.length - 1);
      const barHeight = 24 * volume / maxVolume;
      svg.insertAdjacentHTML('beforeend', `<rect aria-label="Volume" x="${x - barWidth / 2}" y="${baseline - barHeight}" width="${barWidth}" height="${barHeight}" fill="#94a3b8" opacity="0.55"/>`);
    });
  }

  if (document.getElementById('chartVwap')?.checked) {
    const values = calculateVwap(points);
    const coords = values.map((value, index) => {
      const x = chartType === 'candlestick'
        ? pad + xStep * (index + 0.5)
        : pad + index * (width - pad * 2) / Math.max(1, points.length - 1);
      return `${x},${yFor(value)}`;
    });
    svg.insertAdjacentHTML('beforeend', `<polyline aria-label="VWAP" fill="none" stroke="#06b6d4" stroke-width="2.5" stroke-dasharray="7 4" points="${coords.join(' ')}"/>`);
  }
}

function calculateBollingerBands(points, period = 20, multiplier = 2) {
  const closes = points.map(point => Number(point.c));
  const middle = [], upper = [], lower = [];
  for (let index = 0; index < closes.length; index++) {
    if (index + 1 < period) { middle.push(null); upper.push(null); lower.push(null); continue; }
    const window = closes.slice(index - period + 1, index + 1);
    const mean = window.reduce((sum, value) => sum + value, 0) / period;
    const variance = window.reduce((sum, value) => sum + (value - mean) * (value - mean), 0) / period;
    const deviation = Math.sqrt(variance);
    middle.push(mean); upper.push(mean + multiplier * deviation); lower.push(mean - multiplier * deviation);
  }
  return {middle, upper, lower};
}

function calculateRsi(points, period = 14) {
  const closes = points.map(point => Number(point.c));
  const values = new Array(closes.length).fill(null);
  if (closes.length <= period) return values;
  let gain = 0, loss = 0;
  for (let index = 1; index <= period; index++) {
    const change = closes[index] - closes[index - 1];
    if (change >= 0) gain += change; else loss += Math.abs(change);
  }
  let averageGain = gain / period;
  let averageLoss = loss / period;
  values[period] = averageLoss === 0 ? 100 : 100 - (100 / (1 + averageGain / averageLoss));
  for (let index = period + 1; index < closes.length; index++) {
    const change = closes[index] - closes[index - 1];
    const currentGain = change >= 0 ? change : 0;
    const currentLoss = change < 0 ? Math.abs(change) : 0;
    averageGain = (averageGain * (period - 1) + currentGain) / period;
    averageLoss = (averageLoss * (period - 1) + currentLoss) / period;
    values[index] = averageLoss === 0 ? 100 : 100 - (100 / (1 + averageGain / averageLoss));
  }
  return values;
}

function appendBollingerBands(svg, points, yFor, chartType, width, pad) {
  if (!document.getElementById('chartBollinger')?.checked) return;
  const bands = calculateBollingerBands(points);
  const xStep = (width - pad * 2) / Math.max(1, points.length);
  const series = [
    {values:bands.upper, color:'#f97316', label:'Bollinger Upper'},
    {values:bands.middle, color:'#64748b', label:'Bollinger Middle'},
    {values:bands.lower, color:'#3b82f6', label:'Bollinger Lower'},
  ];
  series.forEach(seriesItem => {
    const coords = seriesItem.values.map((value, index) => {
      if (value === null) return null;
      const x = chartType === 'candlestick'
        ? pad + xStep * (index + 0.5)
        : pad + index * (width - pad * 2) / Math.max(1, points.length - 1);
      return `${x},${yFor(value)}`;
    }).filter(Boolean);
    if (coords.length) svg.insertAdjacentHTML('beforeend', `<polyline aria-label="${seriesItem.label}" fill="none" stroke="${seriesItem.color}" stroke-width="1.5" stroke-dasharray="5 3" points="${coords.join(' ')}"/>`);
  });
}

function renderRsiPanel(points) {
  const box = document.getElementById('stockRsiBox');
  const svg = document.getElementById('stockRsiSvg');
  const meta = document.getElementById('stockRsiMeta');
  if (!box || !svg) return;
  if (!document.getElementById('chartRsi')?.checked) { box.classList.add('hidden'); return; }
  box.classList.remove('hidden');
  const width = 900, height = 180, pad = 24;
  const values = calculateRsi(points);
  const xStep = (width - pad * 2) / Math.max(1, points.length - 1);
  const yFor = value => pad + (100 - value) * (height - pad * 2) / 100;
  const elements = ['<g aria-label="RSI 14 chart">'];
  [70, 30].forEach(level => elements.push(`<line x1="${pad}" y1="${yFor(level)}" x2="${width-pad}" y2="${yFor(level)}" stroke="#94a3b8" stroke-width="1" stroke-dasharray="5 4"/>`));
  const coords = values.map((value, index) => value === null ? null : `${pad + index * xStep},${yFor(value)}`).filter(Boolean);
  if (coords.length) elements.push(`<polyline fill="none" stroke="#7c3aed" stroke-width="2.5" points="${coords.join(' ')}"/>`);
  elements.push('</g>');
  svg.setAttribute('viewBox', `0 0 ${width} ${height}`);
  svg.innerHTML = elements.join('');
  const latest = [...values].reverse().find(value => value !== null);
  if (meta) meta.textContent = latest === undefined ? 'Need at least 15 points for RSI.' : `Latest RSI: ${latest.toFixed(2)} • Overbought 70 • Oversold 30`;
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

function getSelectedSymbol() {
  const etf = document.getElementById('etfSymbol');
  if (etf && etf.value) return etf.value;
  return document.getElementById('stockSymbol')?.value || '';
}

async function appendCountryIndexComparison(svg, points) {
  if (!svg || !points.length) return;
  const country = document.getElementById('country')?.value || 'US';
  const range = document.getElementById('chartRange')?.value || '1mo';
  const interval = document.getElementById('chartInterval')?.value || '1d';
  if (!document.getElementById('chartCountryIndex')?.checked) return;
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 8000);
  try {
    const response = await fetch(`/api/index-history?country=${encodeURIComponent(country)}&period=${encodeURIComponent(range)}&interval=${encodeURIComponent(interval)}`, {headers:{Accept:'application/json'}, redirect:'follow', signal:controller.signal});
    const data = await response.json();
    if (!response.ok || !data.success || !Array.isArray(data.points) || !data.points.length) return;
    const indexPoints = data.points;
    const stockBase = Number(points[0]?.c || 0);
    const indexBase = Number(indexPoints[0]?.c || 0);
    if (!stockBase || !indexBase) return;
    const normalizedStock = points.map(point => 100 * Number(point.c) / stockBase);
    const normalizedIndex = indexPoints.map(point => 100 * Number(point.c) / indexBase);
    const allValues = normalizedStock.concat(normalizedIndex);
    const min = Math.min(...allValues), max = Math.max(...allValues), span = max - min || 1;
    const width = 900, height = 280, pad = 30;
    const yFor = value => pad + (max - value) * (height - pad * 2) / span;
    const stockCoords = normalizedStock.map((value, index) => {
      const x = pad + index * (width - pad * 2) / Math.max(1, normalizedStock.length - 1);
      return `${x},${yFor(value)}`;
    });
    const indexCoords = normalizedIndex.map((value, index) => {
      const x = pad + index * (width - pad * 2) / Math.max(1, normalizedIndex.length - 1);
      return `${x},${yFor(value)}`;
    });
    svg.insertAdjacentHTML('beforeend', `<polyline aria-label="Instrument performance" fill="none" stroke="#2563eb" stroke-width="3" points="${stockCoords.join(' ')}"/>`);
    svg.insertAdjacentHTML('beforeend', `<polyline aria-label="${data.name || 'Country index'}" fill="none" stroke="#ef4444" stroke-width="2.5" stroke-dasharray="8 4" points="${indexCoords.join(' ')}"/>`);
  } catch (error) {
    return;
  } finally {
    clearTimeout(timeout);
  }
}
