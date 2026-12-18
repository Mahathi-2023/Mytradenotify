let chartState = null;
let stockChartRequestSequence=0;
let companyInfoRequestSequence=0;
let companyComparisonRequestSequence=0;
let earningsAnnouncementRequestSequence=0;
let dividendDatesRequestSequence=0;
let stockSplitsRequestSequence=0;
let exchangeFilingsRequestSequence=0;
let companyInfoData=null;

function setStockDetailsMessage(message) {
  const target = document.getElementById('stockDetails');
  if (target) {
    target.innerHTML = message;
    target.classList.remove('hidden');
  }
}

function hideStockDetails() { document.getElementById('stockDetails')?.classList.add('hidden'); }
function hideStockChart() { stockChartRequestSequence++; document.getElementById('stockChartBox')?.classList.add('hidden'); }
function hideCompanyInfo() { companyInfoRequestSequence++; companyComparisonRequestSequence++; earningsAnnouncementRequestSequence++; dividendDatesRequestSequence++; stockSplitsRequestSequence++; exchangeFilingsRequestSequence++; companyInfoData=null; document.getElementById('companyInfoBox')?.classList.add('hidden'); }

function formatCompactCurrency(value, currency) {
  if (value === null || value === undefined || value === '') return 'Not available';
  const amount = Number(value);
  if (!Number.isFinite(amount) || amount < 0) return 'Not available';
  const code = String(currency || '').trim().toUpperCase();
  if (!/^[A-Z]{3}$/.test(code)) return new Intl.NumberFormat(undefined, {notation:'compact', maximumFractionDigits:2}).format(amount);
  try {
    return new Intl.NumberFormat(undefined, {style:'currency', currency:code, notation:'compact', maximumFractionDigits:2}).format(amount);
  } catch (error) {
    return `${code} ${new Intl.NumberFormat(undefined, {notation:'compact', maximumFractionDigits:2}).format(amount)}`;
  }
}

function formatDebtToEquity(value) {
  if (value === null || value === undefined || value === '') return 'Not available';
  const percent = Number(value);
  if (!Number.isFinite(percent)) return 'Not available';
  return `${new Intl.NumberFormat(undefined, {maximumFractionDigits:2}).format(percent)}%`;
}

function formatValuationRatio(value) {
  if (value === null || value === undefined || value === '') return 'Not available';
  const ratio = Number(value);
  if (!Number.isFinite(ratio)) return 'Not available';
  return `${new Intl.NumberFormat(undefined, {maximumFractionDigits:2}).format(ratio)}x`;
}

function formatDividendYield(value) {
  if (value === null || value === undefined || value === '') return 'Not available';
  const yieldValue = Number(value);
  if (!Number.isFinite(yieldValue) || yieldValue < 0) return 'Not available';
  return new Intl.NumberFormat(undefined, {style:'percent', maximumFractionDigits:2}).format(yieldValue);
}

function formatGrowthRate(value) {
  if (value === null || value === undefined || value === '') return 'Not available';
  const growth = Number(value);
  if (!Number.isFinite(growth)) return 'Not available';
  return new Intl.NumberFormat(undefined, {style:'percent', maximumFractionDigits:2}).format(growth);
}

function setCompanyInfo(data) {
  const box = document.getElementById('companyInfoBox');
  const grid = document.getElementById('companyInfoGrid');
  if (!box || !grid) return;
  companyComparisonRequestSequence++;
  const comparison = document.getElementById('companyPeerComparison');
  const comparisonButton = document.getElementById('companyCompareButton');
  const fundInfo = document.getElementById('etfFundInfo');
  const earningsInfo = document.getElementById('earningsAnnouncementInfo');
  const earningsButton = document.getElementById('earningsAnnouncementButton');
  const dividendInfo = document.getElementById('dividendDatesInfo');
  const dividendButton = document.getElementById('dividendDatesButton');
  const splitsInfo = document.getElementById('stockSplitsInfo');
  const splitsButton = document.getElementById('stockSplitsButton');
  const filingsInfo = document.getElementById('exchangeFilingsInfo');
  const filingsButton = document.getElementById('exchangeFilingsButton');
  companyInfoData = data;
  if (comparison) { comparison.classList.add('hidden'); comparison.innerHTML = ''; }
  dividendDatesRequestSequence++;
  if (dividendInfo) { dividendInfo.classList.add('hidden'); dividendInfo.innerHTML = ''; }
  if (dividendButton) { dividendButton.disabled = false; dividendButton.textContent = 'Load dividend dates'; }
  stockSplitsRequestSequence++;
  if (splitsInfo) { splitsInfo.classList.add('hidden'); splitsInfo.innerHTML = ''; }
  if (splitsButton) { splitsButton.disabled = false; splitsButton.textContent = 'Load stock-split history'; }
  exchangeFilingsRequestSequence++;
  if (filingsInfo) { filingsInfo.classList.add('hidden'); filingsInfo.innerHTML = ''; }
  if (filingsButton) { filingsButton.disabled = false; filingsButton.textContent = 'Load exchange filings'; }
  earningsAnnouncementRequestSequence++;
  if (earningsInfo) { earningsInfo.classList.add('hidden'); earningsInfo.innerHTML = ''; }
  if (earningsButton) { earningsButton.disabled = false; earningsButton.textContent = 'Load earnings announcement'; }
  if (comparisonButton) { comparisonButton.disabled = false; comparisonButton.textContent = 'Compare industry peers'; }
  box.classList.remove('hidden');
  if (data.instrument_type === 'ETF') {
    if (comparisonButton) comparisonButton.classList.add('hidden');
    if (earningsButton) earningsButton.classList.add('hidden');
    grid.innerHTML = [
      ['Company', data.company_name || data.symbol], ['Sector', data.sector],
      ['Exchange', data.exchange], ['Currency', data.currency],
    ].map(([label, value]) => `<div><strong>${escapeHtml(label)}</strong><br>${escapeHtml(value || 'Not available')}</div>`).join('');
    if (fundInfo) {
      const holdings = Array.isArray(data.top_holdings) ? data.top_holdings : [];
      const rows = holdings.map(item => `<tr><td>${escapeHtml(item.symbol)}</td><td>${escapeHtml(item.name)}</td><td>${escapeHtml(formatGrowthRate(item.weight))}</td></tr>`).join('');
      fundInfo.innerHTML = `<div class="company-grid"><div><strong>Expense Ratio</strong><br>${escapeHtml(formatGrowthRate(data.expense_ratio))}</div><div><strong>Assets Under Management</strong><br>${escapeHtml(formatCompactCurrency(data.assets_under_management, data.currency))}</div><div><strong>Top 5 Concentration</strong><br>${escapeHtml(formatGrowthRate(data.top_five_concentration))}</div></div><div class="company-section"><div class="company-section-title">Top Holdings</div>${rows ? `<div style="overflow-x:auto"><table style="width:100%;border-collapse:collapse"><thead><tr><th style="text-align:left">Symbol</th><th style="text-align:left">Holding</th><th style="text-align:right">Weight</th></tr></thead><tbody>${rows}</tbody></table></div>` : '<div class="company-note">Holdings data not available.</div>'}</div>`;
      fundInfo.classList.remove('hidden');
    }
    return;
  }
  if (fundInfo) { fundInfo.classList.add('hidden'); fundInfo.innerHTML = ''; }
  if (comparisonButton) comparisonButton.classList.remove('hidden');
  if (earningsButton) earningsButton.classList.remove('hidden');
  grid.innerHTML = [
    ['Company', data.company_name || data.symbol],
    ['CEO', data.ceo], ['Sector', data.sector], ['Industry', data.industry],
    ['Country', data.country], ['Exchange', data.exchange], ['Currency', data.currency],
    ['Website', data.website], ['Market Cap', formatCompactCurrency(data.market_cap, data.currency)],
    ['P/E (Trailing)', formatValuationRatio(data.trailing_pe)],
    ['P/E (Forward)', formatValuationRatio(data.forward_pe)],
    ['P/B', formatValuationRatio(data.price_to_book)],
    ['Dividend Yield', formatDividendYield(data.dividend_yield)],
    ['Forward EPS Growth (estimate)', formatGrowthRate(data.forward_eps_growth)],
    ['Revenue Growth', formatGrowthRate(data.revenue_growth)],
    ['Total Debt', formatCompactCurrency(data.total_debt, data.currency)],
    ['Debt-to-Equity', formatDebtToEquity(data.debt_to_equity)],
  ].map(([label, value]) => `<div><strong>${escapeHtml(label)}</strong><br>${escapeHtml(value || 'Not available')}</div>`).join('');
  if (data.business_summary) {
    grid.insertAdjacentHTML('beforeend', `<div class="company-summary"><strong>Business Summary</strong><br>${escapeHtml(data.business_summary)}</div>`);
  }
}

function formatComparisonMetric(value, formatter, currency) {
  if (value === null || value === undefined) return 'Not available';
  if (formatter === 'currency') return formatCompactCurrency(value, currency);
  if (formatter === 'ratio') return formatValuationRatio(value);
  if (formatter === 'yield') return formatDividendYield(value);
  if (formatter === 'growth') return formatGrowthRate(value);
  if (formatter === 'leverage') return formatDebtToEquity(value);
  return 'Not available';
}

function formatEarningsDate(value) {
  const parsed = new Date(String(value || '') + 'T00:00:00');
  return Number.isNaN(parsed.getTime()) ? String(value || '') : parsed.toLocaleDateString(undefined, {year:'numeric', month:'short', day:'numeric'});
}

function formatEarningsEstimate(value, currency, compact) {
  if (value === null || value === undefined || value === '') return 'Not available';
  const amount = Number(value);
  if (!Number.isFinite(amount)) return 'Not available';
  const options = {maximumFractionDigits:2};
  if (compact) options.notation = 'compact';
  const code = String(currency || '').trim().toUpperCase();
  if (/^[A-Z]{3}$/.test(code)) {
    try { return new Intl.NumberFormat(undefined, {...options, style:'currency', currency:code}).format(amount); }
    catch (error) { /* fall back to a plain number */ }
  }
  return new Intl.NumberFormat(undefined, options).format(amount);
}

function renderEarningsAnnouncement(data) {
  const box = document.getElementById('earningsAnnouncementInfo');
  if (!box) return;
  if (!data.available) {
    box.innerHTML = `<div class="company-note">${escapeHtml(data.message || 'No upcoming earnings announcement is available.')}</div>`;
    box.classList.remove('hidden');
    return;
  }
  const dates = Array.isArray(data.earnings_dates) ? data.earnings_dates.map(formatEarningsDate) : [];
  const rows = [['EPS Estimate', formatEarningsEstimate(data.eps_estimate, companyInfoData?.currency, false)],
    ['Revenue Estimate', formatEarningsEstimate(data.revenue_estimate, companyInfoData?.currency, true)]];
  if (data.eps_low !== null && data.eps_high !== null) rows.push(['EPS Estimate Range', `${formatEarningsEstimate(data.eps_low, companyInfoData?.currency, false)} – ${formatEarningsEstimate(data.eps_high, companyInfoData?.currency, false)}`]);
  if (data.revenue_low !== null && data.revenue_high !== null) rows.push(['Revenue Estimate Range', `${formatEarningsEstimate(data.revenue_low, companyInfoData?.currency, true)} – ${formatEarningsEstimate(data.revenue_high, companyInfoData?.currency, true)}`]);
  box.innerHTML = `<div class="company-section"><div class="company-section-title">Upcoming Earnings (Yahoo estimate)</div><div class="company-grid"><div><strong>Expected Date${dates.length === 1 ? '' : ' Window'}</strong><br>${escapeHtml(dates.join(' – ') || 'Not available')}</div>${rows.map(([label, value]) => `<div><strong>${escapeHtml(label)}</strong><br>${escapeHtml(value)}</div>`).join('')}</div><div class="company-note">Announcement dates and analyst estimates may change.</div></div>`;
  box.classList.remove('hidden');
}

async function loadEarningsAnnouncement() {
  const box = document.getElementById('earningsAnnouncementInfo');
  const button = document.getElementById('earningsAnnouncementButton');
  const symbol = getSelectedSymbol();
  const country = document.getElementById('country')?.value || 'US';
  if (!box || !button || !symbol || document.getElementById('etfSymbol')?.value === symbol) return;
  const sequence = ++earningsAnnouncementRequestSequence;
  button.disabled = true;
  box.classList.remove('hidden');
  box.innerHTML = '<div class="company-note">Loading earnings announcement...</div>';
  try {
    const response = await fetch(`/api/earnings-announcement?symbol=${encodeURIComponent(symbol)}&country=${encodeURIComponent(country)}`, {headers:{'Accept':'application/json'},redirect:'follow'});
    const data = await response.json();
    if (sequence !== earningsAnnouncementRequestSequence || document.getElementById('country')?.value !== country || getSelectedSymbol() !== symbol) return;
    if (!response.ok || !data.success) throw new Error(data.message || 'Earnings data unavailable');
    renderEarningsAnnouncement(data);
    button.textContent = 'Earnings information loaded';
  } catch (error) {
    if (sequence === earningsAnnouncementRequestSequence) {
      box.innerHTML = '<div class="company-note">Earnings announcement data is temporarily unavailable.</div>';
      button.disabled = false;
    }
  }
}

function renderDividendDates(data) {
  const box = document.getElementById('dividendDatesInfo');
  if (!box) return;
  if (!data.available) {
    box.innerHTML = `<div class="company-note">${escapeHtml(data.message || 'No upcoming dividend dates are available.')}</div>`;
    box.classList.remove('hidden');
    return;
  }
  const exDate = data.ex_dividend_date ? formatEarningsDate(data.ex_dividend_date) : 'Not available';
  const paymentDate = data.payment_date ? formatEarningsDate(data.payment_date) : 'Not available';
  box.innerHTML = `<div class="company-section"><div class="company-section-title">Dividend Dates</div><div class="company-grid"><div><strong>Ex-Dividend Date</strong><br>${escapeHtml(exDate)}</div><div><strong>Payment Date</strong><br>${escapeHtml(paymentDate)}</div></div><div class="company-note">Dates are subject to change; confirm with the fund or company before relying on them.</div></div>`;
  box.classList.remove('hidden');
}

async function loadDividendDates() {
  const box = document.getElementById('dividendDatesInfo');
  const button = document.getElementById('dividendDatesButton');
  const symbol = getSelectedSymbol();
  const country = document.getElementById('country')?.value || 'US';
  if (!box || !button || !symbol) return;
  const sequence = ++dividendDatesRequestSequence;
  button.disabled = true;
  box.classList.remove('hidden');
  box.innerHTML = '<div class="company-note">Loading dividend dates...</div>';
  try {
    const response = await fetch(`/api/dividend-dates?symbol=${encodeURIComponent(symbol)}&country=${encodeURIComponent(country)}`, {headers:{'Accept':'application/json'},redirect:'follow'});
    const data = await response.json();
    if (sequence !== dividendDatesRequestSequence || document.getElementById('country')?.value !== country || getSelectedSymbol() !== symbol) return;
    if (!response.ok || !data.success) throw new Error(data.message || 'Dividend date data unavailable');
    renderDividendDates(data);
    button.textContent = 'Dividend dates loaded';
  } catch (error) {
    if (sequence === dividendDatesRequestSequence) {
      box.innerHTML = '<div class="company-note">Dividend date data is temporarily unavailable.</div>';
      button.disabled = false;
    }
  }
}

function formatSplitRatio(factor) {
  const value = Number(factor);
  if (!Number.isFinite(value) || value <= 0) return 'Not available';
  if (value >= 1) return `${new Intl.NumberFormat(undefined, {maximumFractionDigits:2}).format(value)}:1`;
  return `1:${new Intl.NumberFormat(undefined, {maximumFractionDigits:2}).format(1 / value)}`;
}

function renderStockSplits(data) {
  const box = document.getElementById('stockSplitsInfo');
  if (!box) return;
  if (!data.available || !Array.isArray(data.splits) || !data.splits.length) {
    box.innerHTML = `<div class="company-note">${escapeHtml(data.message || 'No stock-split history is available.')}</div>`;
    box.classList.remove('hidden');
    return;
  }
  const rows = data.splits.map(split => `<tr><td>${escapeHtml(formatEarningsDate(split.date))}</td><td>${escapeHtml(formatSplitRatio(split.factor))}</td></tr>`).join('');
  box.innerHTML = `<div class="company-section"><div class="company-section-title">Recent Historical Splits</div><div style="overflow-x:auto"><table style="width:100%;border-collapse:collapse"><thead><tr><th style="text-align:left">Date</th><th style="text-align:left">Split Ratio</th></tr></thead><tbody>${rows}</tbody></table></div></div>`;
  box.classList.remove('hidden');
}

async function loadStockSplits() {
  const box = document.getElementById('stockSplitsInfo');
  const button = document.getElementById('stockSplitsButton');
  const symbol = getSelectedSymbol();
  const country = document.getElementById('country')?.value || 'US';
  if (!box || !button || !symbol) return;
  const sequence = ++stockSplitsRequestSequence;
  button.disabled = true;
  box.classList.remove('hidden');
  box.innerHTML = '<div class="company-note">Loading stock-split history...</div>';
  try {
    const response = await fetch(`/api/stock-splits?symbol=${encodeURIComponent(symbol)}&country=${encodeURIComponent(country)}`, {headers:{'Accept':'application/json'},redirect:'follow'});
    const data = await response.json();
    if (sequence !== stockSplitsRequestSequence || document.getElementById('country')?.value !== country || getSelectedSymbol() !== symbol) return;
    if (!response.ok || !data.success) throw new Error(data.message || 'Stock-split data unavailable');
    renderStockSplits(data);
    button.textContent = 'Split history loaded';
  } catch (error) {
    if (sequence === stockSplitsRequestSequence) {
      box.innerHTML = '<div class="company-note">Stock-split data is temporarily unavailable.</div>';
      button.disabled = false;
    }
  }
}

function renderExchangeFilings(data) {
  const box = document.getElementById('exchangeFilingsInfo');
  if (!box) return;
  const filings = Array.isArray(data.filings) ? data.filings : [];
  const sources = Array.isArray(data.sources) ? data.sources : [];
  const filingRows = filings.map(filing => `<tr><td>${escapeHtml(formatEarningsDate(filing.date))}</td><td>${escapeHtml(filing.type)}</td><td>${escapeHtml(filing.title)}</td><td><a href="${escapeHtml(filing.url)}" target="_blank" rel="noopener noreferrer">Open filing</a></td></tr>`).join('');
  const portalLinks = sources.map(source => `<li><a href="${escapeHtml(source.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(source.name)}</a> — ${escapeHtml(source.description)}</li>`).join('');
  const sectionTitle = data.country === 'US' ? 'Recent SEC Filings' : 'Official Exchange Filing Search';
  const noData = data.message ? `<div class="company-note">${escapeHtml(data.message)}</div>` : '';
  const table = filingRows ? `<div style="overflow-x:auto"><table style="width:100%;border-collapse:collapse"><thead><tr><th style="text-align:left">Filed</th><th style="text-align:left">Type</th><th style="text-align:left">Title</th><th></th></tr></thead><tbody>${filingRows}</tbody></table></div>` : '';
  box.innerHTML = `<div class="company-section"><div class="company-section-title">${sectionTitle}</div>${noData}${table}${portalLinks ? `<ul class="company-list">${portalLinks}</ul>` : ''}</div>`;
  box.classList.remove('hidden');
}

async function loadExchangeFilings() {
  const box = document.getElementById('exchangeFilingsInfo');
  const button = document.getElementById('exchangeFilingsButton');
  const symbol = getSelectedSymbol();
  const country = document.getElementById('country')?.value || 'US';
  if (!box || !button || !symbol) return;
  const sequence = ++exchangeFilingsRequestSequence;
  button.disabled = true;
  box.classList.remove('hidden');
  box.innerHTML = '<div class="company-note">Loading exchange filings...</div>';
  try {
    const response = await fetch(`/api/exchange-filings?symbol=${encodeURIComponent(symbol)}&country=${encodeURIComponent(country)}`, {headers:{'Accept':'application/json'},redirect:'follow'});
    const data = await response.json();
    if (sequence !== exchangeFilingsRequestSequence || document.getElementById('country')?.value !== country || getSelectedSymbol() !== symbol) return;
    if (!response.ok || !data.success) throw new Error(data.message || 'Filing data unavailable');
    renderExchangeFilings(data);
    button.textContent = 'Exchange filings loaded';
  } catch (error) {
    if (sequence === exchangeFilingsRequestSequence) {
      box.innerHTML = '<div class="company-note">Exchange filing data is temporarily unavailable.</div>';
      button.disabled = false;
    }
  }
}

function renderCompanyPeerComparison(data) {
  const box = document.getElementById('companyPeerComparison');
  if (!box) return;
  if (!data.available || !Array.isArray(data.peers) || !data.peers.length) {
    box.innerHTML = `<div style="padding:10px;color:#64748b">${escapeHtml(data.message || 'Peer comparison is unavailable.')}</div>`;
    box.classList.remove('hidden');
    return;
  }
  const columns = [
    ['Company', null], ['Market Cap', 'currency'], ['P/E', 'ratio'], ['P/B', 'ratio'],
    ['Dividend Yield', 'yield'], ['Revenue Growth', 'growth'], ['Debt-to-Equity', 'leverage'],
  ];
  const companyRows = [data.company, ...data.peers];
  const heading = [data.sector, data.industry].filter(Boolean).map(escapeHtml).join(' · ');
  const tableRows = companyRows.map(function(company, index) {
    const cells = columns.map(function(column, columnIndex) {
      const field = ['name','market_cap','trailing_pe','price_to_book','dividend_yield','revenue_growth','debt_to_equity'][columnIndex];
      const value = columnIndex === 0 ? escapeHtml(company.name || company.symbol) + ' (' + escapeHtml(company.symbol) + ')' : escapeHtml(formatComparisonMetric(company[field], column[1], company.currency));
      return `<td style="padding:7px;border-bottom:1px solid #e2e8f0">${value}</td>`;
    }).join('');
    return `<tr${index === 0 ? ' style="font-weight:600;background:#f8fafc"' : ''}>${cells}</tr>`;
  }).join('');
  const median = data.peer_medians || {};
  const medianRow = `<tr style="font-weight:600;background:#eff6ff"><td style="padding:7px">Industry peer median</td><td style="padding:7px">Not compared</td><td style="padding:7px">${escapeHtml(formatValuationRatio(median.trailing_pe))}</td><td style="padding:7px">${escapeHtml(formatValuationRatio(median.price_to_book))}</td><td style="padding:7px">${escapeHtml(formatDividendYield(median.dividend_yield))}</td><td style="padding:7px">${escapeHtml(formatGrowthRate(median.revenue_growth))}</td><td style="padding:7px">${escapeHtml(formatDebtToEquity(median.debt_to_equity))}</td></tr>`;
  const headers = columns.map(column => `<th style="padding:7px;text-align:left;border-bottom:1px solid #cbd5e1">${escapeHtml(column[0])}</th>`).join('');
  box.innerHTML = `<div style="margin-top:12px"><strong>Sector and industry peer comparison${heading ? ' · ' + heading : ''}</strong><div style="font-size:12px;color:#64748b;margin:4px 0 8px">Peers are leading companies in the same industry. The median excludes the selected company.</div><div style="overflow-x:auto"><table style="width:100%;border-collapse:collapse;font-size:12px"><thead><tr>${headers}</tr></thead><tbody>${tableRows}${medianRow}</tbody></table></div></div>`;
  box.classList.remove('hidden');
}

async function loadCompanyPeerComparison() {
  const box = document.getElementById('companyPeerComparison');
  const button = document.getElementById('companyCompareButton');
  const symbol = getSelectedSymbol();
  const country = document.getElementById('country')?.value || 'US';
  if (!box || !button || !symbol) return;
  const sequence = ++companyComparisonRequestSequence;
  button.disabled = true;
  box.classList.remove('hidden');
  box.innerHTML = '<div style="padding:10px;color:#64748b">Loading industry peers...</div>';
  try {
    const response = await fetch(`/api/company-peer-comparison?symbol=${encodeURIComponent(symbol)}&country=${encodeURIComponent(country)}`, {headers:{'Accept':'application/json'},redirect:'follow'});
    const data = await response.json();
    if (sequence !== companyComparisonRequestSequence || document.getElementById('country')?.value !== country || getSelectedSymbol() !== symbol) return;
    if (!response.ok || !data.success) throw new Error(data.message || 'Peer comparison unavailable');
    renderCompanyPeerComparison(data);
    button.textContent = 'Comparison loaded';
  } catch (error) {
    if (sequence === companyComparisonRequestSequence) {
      box.innerHTML = '<div style="padding:10px;color:#b91c1c">Industry peer comparison is temporarily unavailable.</div>';
      button.disabled = false;
    }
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
  bindChartHover(svg);
}

function chartPointIndexFromPointer(clientX, bounds, pointCount) {
  if (!pointCount || !bounds?.width) return -1;
  const chartWidth = 900, pad = 30;
  const normalizedX = (clientX - bounds.left) / bounds.width * chartWidth;
  const position = (normalizedX - pad) / (chartWidth - pad * 2);
  return Math.max(0, Math.min(pointCount - 1, Math.round(position * (pointCount - 1))));
}

function bindChartHover(svg) {
  if (!svg || svg.dataset.hoverBound === 'true') return;
  svg.dataset.hoverBound = 'true';
  svg.addEventListener('pointermove', showChartHover);
  svg.addEventListener('pointerleave', hideChartHover);
}

function showChartHover(event) {
  const svg = document.getElementById('stockChartSvg');
  const tooltip = document.getElementById('chartHoverTooltip');
  const plot = document.getElementById('stockChartPlot');
  const points = chartState?.points || [];
  if (!svg || !tooltip || !plot || !points.length) return;

  const bounds = svg.getBoundingClientRect();
  const index = chartPointIndexFromPointer(event.clientX, bounds, points.length);
  if (index < 0) return;
  const point = points[index];
  const pad = 30, width = 900;
  const chartType = document.getElementById('chartType')?.value || 'line';
  const xStep = (width - pad * 2) / Math.max(1, points.length);
  const x = chartType === 'candlestick'
    ? pad + xStep * (index + 0.5)
    : pad + index * (width - pad * 2) / Math.max(1, points.length - 1);
  svg.querySelector('#chartHoverCrosshair')?.remove();
  svg.insertAdjacentHTML('beforeend', `<line id="chartHoverCrosshair" x1="${x}" y1="20" x2="${x}" y2="260" stroke="#64748b" stroke-width="1" stroke-dasharray="4 3" pointer-events="none"/>`);

  const value = (key) => Number.isFinite(Number(point[key])) ? formatNumber(point[key], 2) : '—';
  tooltip.innerHTML = `<strong>${escapeHtml(point.t || '')}</strong><br>Open ${value('o')} · High ${value('h')}<br>Low ${value('l')} · Close ${value('c')}<br>Volume ${escapeHtml(formatCompactNumber(point.v))}`;
  const plotBounds = plot.getBoundingClientRect();
  tooltip.style.left = `${Math.max(4, Math.min(event.clientX - plotBounds.left + 12, plotBounds.width - tooltip.offsetWidth - 4))}px`;
  tooltip.style.top = `${Math.max(4, event.clientY - plotBounds.top - 12)}px`;
  tooltip.classList.remove('hidden');
}

function hideChartHover() {
  document.getElementById('chartHoverTooltip')?.classList.add('hidden');
  document.getElementById('chartHoverCrosshair')?.remove();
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
    const instrumentType = document.getElementById('etfSymbol')?.value === symbol ? 'ETF' : 'Stock';
    const response = await fetch(`/api/stock-company-info?symbol=${encodeURIComponent(symbol)}&country=${encodeURIComponent(country)}&instrument_type=${instrumentType}`, {headers: {'Accept': 'application/json'}, redirect: 'follow'});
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
