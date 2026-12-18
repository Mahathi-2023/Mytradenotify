let portfolioLoadSequence=0;
let companyNewsRequestSequence=0;
function resetCompanyNewsFiltersAndLoad(){document.getElementById('companyNewsSymbol').value='';document.getElementById('companyNewsSector').value='';loadCompanyWatchlistNews();}

function countryCurrency(country) {
  return country === 'IN' ? 'INR' : country === 'CA' ? 'CAD' : 'USD';
}
function formatMoney(value, country) {
  if (value === null || value === undefined || value === '' || Number.isNaN(Number(value))) return '-';
  try { return new Intl.NumberFormat(undefined, {style:'currency', currency:countryCurrency(country), maximumFractionDigits:2}).format(Number(value)); }
  catch (error) { return formatNumber(value, 2); }
}
function signedNumber(value) { const number=Number(value); return `${number>=0?'+':''}${formatNumber(number,2)}`; }

function togglePortfolioPanel(button) {
  const panel=document.getElementById('portfolioPanel');
  if(!panel)return;
  const opening=panel.classList.contains('hidden');
  panel.classList.toggle('hidden',!opening);
  if(button)button.classList.toggle('active',opening);
  if(opening)loadWatchlistPortfolio(document.getElementById('country')?.value||'US');
}

function togglePortfolioTab(button,tab) {
  document.querySelectorAll('.portfolio-tab').forEach(item=>item.classList.remove('active'));
  if(button)button.classList.add('active');
  document.getElementById('watchlistSection')?.classList.toggle('hidden',tab!=='watchlist');
  document.getElementById('portfolioSection')?.classList.toggle('hidden',tab!=='portfolio');
  document.getElementById('alertsSection')?.classList.toggle('hidden',tab!=='alerts');
  document.getElementById('volumeAlertsSection')?.classList.toggle('hidden',tab!=='volume-alerts');
  document.getElementById('breakoutAlertsSection')?.classList.toggle('hidden',tab!=='breakout-alerts');
  document.getElementById('yearWeekAlertsSection')?.classList.toggle('hidden',tab!=='year-week-alerts');
  document.getElementById('rsiAlertsSection')?.classList.toggle('hidden',tab!=='rsi-alerts');
  document.getElementById('customPriceAlertsSection')?.classList.toggle('hidden',tab!=='custom-price-alerts');
  document.getElementById('emailPreferencesSection')?.classList.toggle('hidden',tab!=='alert-preferences');
  if(tab==='alerts')loadPercentageAlerts(document.getElementById('country')?.value||'US');
  if(tab==='volume-alerts')loadVolumeAlerts(document.getElementById('country')?.value||'US');
  if(tab==='breakout-alerts')loadBreakoutAlerts(document.getElementById('country')?.value||'US');
  if(tab==='year-week-alerts')loadYearWeekAlerts(document.getElementById('country')?.value||'US');
  if(tab==='rsi-alerts')loadRsiAlerts(document.getElementById('country')?.value||'US');
  if(tab==='custom-price-alerts')loadCustomPriceAlerts(document.getElementById('country')?.value||'US');
  if(tab==='alert-preferences')loadEmailPreferences();
}

function getSelectedInstrument() {
  const stock=document.getElementById('stockSymbol'), etf=document.getElementById('etfSymbol');
  if(etf&&etf.value){const option=etf.options[etf.selectedIndex];return{symbol:etf.value,name:option?option.text.replace(/\s*\([^)]*\)\s*$/,'').trim():etf.value,instrument_type:'ETF'};}
  if(stock&&stock.value){const option=stock.options[stock.selectedIndex];return{symbol:stock.value,name:option?option.text.replace(/\s*\([^)]*\)\s*$/,'').trim():stock.value,instrument_type:'Stock'};}
  return null;
}

async function loadWatchlistPortfolio(country) {
  const sequence=++portfolioLoadSequence;
  const panel=document.getElementById('portfolioPanel');
  if(!panel||panel.classList.contains('hidden'))return;
  try{
    const response=await fetch(`/api/watchlist-portfolio?country=${encodeURIComponent(country)}`,{redirect:'follow'});
    const data=await response.json();
    if(sequence!==portfolioLoadSequence)return;
    if(!response.ok||!data.success){
      document.getElementById('watchlistStatus').textContent=data.message||'Unable to load portfolio data.';
      document.getElementById('portfolioStatus').textContent=data.message||'Unable to load portfolio data.';
      return;
    }
    renderWatchlist(data,country);
    renderPortfolio(data,country);
  }catch(error){
    document.getElementById('watchlistStatus').textContent='Unable to load watchlist and portfolio.';
    document.getElementById('portfolioStatus').textContent='Unable to load watchlist and portfolio.';
  }
}

function renderWatchlist(data,country) {
  const rows=Array.isArray(data.watchlist)?data.watchlist:[];
  let positive=0, negative=0;
  const summary=document.getElementById('watchlistSummary');
  rows.forEach(item=>{const change=Number(item.quote?.change_percent||0);if(change>0)positive++;if(change<0)negative++;});
  if(summary)summary.innerHTML=`<div class="portfolio-summary-card">Instruments<strong>${rows.length}</strong></div><div class="portfolio-summary-card">Gainers<strong class="portfolio-positive">${positive}</strong></div><div class="portfolio-summary-card">Decliners<strong class="portfolio-negative">${negative}</strong></div>`;
  const tbody=document.querySelector('#watchlistTable tbody');
  if(!tbody)return;
  if(!rows.length){tbody.innerHTML='<tr><td colspan="8"><div class="portfolio-empty">No watchlist instruments for this country.</div></td></tr>';return;}
  tbody.innerHTML=rows.map(item=>{
    const quote=item.quote||null;
    const change=quote?Number(quote.change):null;
    const changePercent=quote?Number(quote.change_percent):null;
    const changeClass=changePercent===null||Number.isNaN(changePercent)||changePercent===0?'stock-change-neutral':changePercent>0?'stock-change-positive':'stock-change-negative';
    return `<tr><td>${escapeHtml(item.instrument_type)}</td><td>${escapeHtml(item.symbol)}</td><td>${escapeHtml(item.name||item.symbol)}</td><td>${escapeHtml(country)}</td><td>${quote?formatMoney(quote.price,country):'-'}</td><td class="${changeClass}">${change===null?'-':signedNumber(change)}</td><td class="${changeClass}">${changePercent===null||Number.isNaN(changePercent)?'-':signedNumber(changePercent)+'%'}</td><td><button type="button" class="portfolio-remove" onclick="removeWatchlistItem('${escapeHtml(item.key)}')">Remove</button></td></tr>`;
  }).join('');
}

function renderPortfolio(data,country) {
  const summary=data.summary||{};
  const summaryBox=document.getElementById('portfolioSummary');
  if(summaryBox){
    const unrealized=Number(summary.unrealized_gain||0), realized=Number(summary.realized_gain||0);
    summaryBox.innerHTML=`<div class="portfolio-summary-card">Market Value<strong>${formatMoney(summary.total_market_value,country)}</strong></div><div class="portfolio-summary-card">Cost Basis<strong>${formatMoney(summary.total_cost_basis,country)}</strong></div><div class="portfolio-summary-card">Unrealized Gain<strong class="${unrealized>=0?'portfolio-positive':'portfolio-negative'}">${formatMoney(unrealized,country)}</strong></div><div class="portfolio-summary-card">Realized Gain<strong class="${realized>=0?'portfolio-positive':'portfolio-negative'}">${formatMoney(realized,country)}</strong></div><div class="portfolio-summary-card">Dividends<strong>${formatMoney(summary.dividends,country)}</strong></div><div class="portfolio-summary-card">Holdings<strong>${summary.holding_count||0}</strong></div>`;
  }
  const holdingsBody=document.querySelector('#portfolioTable tbody');
  const holdings=Array.isArray(data.holdings)?data.holdings:[];
  if(holdingsBody){
    holdingsBody.innerHTML=holdings.length?holdings.map(item=>{const gain=Number(item.unrealized_gain||0),gainPercent=Number(item.unrealized_gain_percent||0),gainClass=gain>=0?'portfolio-positive':'portfolio-negative';return `<tr><td>${escapeHtml(item.instrument_type)}</td><td>${escapeHtml(item.symbol)}</td><td>${escapeHtml(item.name||item.symbol)}</td><td>${escapeHtml(item.country)}</td><td>${formatNumber(item.quantity,8)}</td><td>${formatMoney(item.average_cost,country)}</td><td>${formatMoney(item.cost_basis,country)}</td><td>${formatMoney(item.current_price,country)}</td><td>${formatMoney(item.market_value,country)}</td><td class="${gainClass}">${formatMoney(gain,country)}</td><td class="${gainClass}">${signedNumber(gainPercent)}%</td><td>${formatMoney(item.realized_gain,country)}</td><td>${formatNumber(item.allocation_percent,2)}%</td></tr>`;}).join(''):'<tr><td colspan="13"><div class="portfolio-empty">No open holdings. Add a buy transaction to begin.</div></td></tr>';
  }
  const transactionBody=document.querySelector('#transactionTable tbody');
  const transactions=Array.isArray(data.transactions)?data.transactions:[];
  if(transactionBody){transactionBody.innerHTML=transactions.length?transactions.map(item=>`<tr><td>${escapeHtml(item.transaction_date)}</td><td>${escapeHtml(item.transaction_type)}</td><td>${escapeHtml(item.instrument_type)}</td><td>${escapeHtml(item.symbol)}</td><td>${escapeHtml(item.name||item.symbol)}</td><td>${formatNumber(item.quantity,8)}</td><td>${formatMoney(item.price,country)}</td><td>${formatMoney(item.fees,country)}</td><td><button type="button" class="portfolio-remove" onclick="removePortfolioTransaction('${escapeHtml(item.id)}')">Delete</button></td></tr>`).join(''):'<tr><td colspan="9"><div class="portfolio-empty">No transactions recorded for this country.</div></td></tr>';}
}

async function addSelectedToWatchlist(){const selected=getSelectedInstrument();if(!selected){document.getElementById('watchlistStatus').textContent='Select a Stock or ETF first.';return;}const country=document.getElementById('country')?.value||'US';const response=await fetch('/api/watchlist',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...selected,country})});const data=await response.json();document.getElementById('watchlistStatus').textContent=data.message||(data.success?'Saved.':'Unable to save.');if(data.success)loadWatchlistPortfolio(country);}
async function removeWatchlistItem(key){const country=document.getElementById('country')?.value||'US';const response=await fetch('/api/watchlist',{method:'DELETE',headers:{'Content-Type':'application/json'},body:JSON.stringify({key})});const data=await response.json();document.getElementById('watchlistStatus').textContent=data.message||'Updated.';if(data.success)loadWatchlistPortfolio(country);}
function toggleTransactionForm(){const form=document.getElementById('transactionForm');if(!form)return;form.classList.toggle('hidden');if(!form.classList.contains('hidden')){const selected=getSelectedInstrument();if(selected){document.getElementById('transactionSymbol').value=selected.symbol;document.getElementById('transactionName').value=selected.name;document.getElementById('transactionInstrumentType').value=selected.instrument_type;}document.getElementById('transactionDate').value=new Date().toISOString().slice(0,10);}}
async function savePortfolioTransaction(event){event.preventDefault();const country=document.getElementById('country')?.value||'US';const payload={country,transaction_type:document.getElementById('transactionType').value,instrument_type:document.getElementById('transactionInstrumentType').value,symbol:document.getElementById('transactionSymbol').value,name:document.getElementById('transactionName').value,quantity:document.getElementById('transactionQuantity').value,price:document.getElementById('transactionPrice').value,fees:document.getElementById('transactionFees').value,transaction_date:document.getElementById('transactionDate').value};const response=await fetch('/api/portfolio/transactions',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});const data=await response.json();document.getElementById('portfolioStatus').textContent=data.message||'Transaction updated.';if(data.success){event.target.reset();event.target.classList.add('hidden');loadWatchlistPortfolio(country);}}
async function removePortfolioTransaction(transactionId){if(!transactionId)return;const country=document.getElementById('country')?.value||'US';const response=await fetch(`/api/portfolio/transactions/${encodeURIComponent(transactionId)}`,{method:'DELETE'});const data=await response.json();document.getElementById('portfolioStatus').textContent=data.message||'Transaction deleted.';if(data.success)loadWatchlistPortfolio(country);}

async function loadPerformanceAttribution() {
  const status = document.getElementById('performanceAttributionStatus');
  const panel = document.getElementById('performanceAttributionPanels');
  try {
    status.textContent = 'Calculating current portfolio attribution…';
    const response = await fetch('/api/portfolio/performance-attribution', {redirect:'follow'});
    const data = await response.json();
    if (!response.ok || !data.success) throw new Error(data.message || 'Unable to calculate attribution.');
    const totals = data.totals || {};
    document.getElementById('performanceAttributionSummary').innerHTML = `<div class="portfolio-summary-card">Realized Gain<strong>${formatNumber(totals.realized_gain,2)}</strong></div><div class="portfolio-summary-card">Unrealized Gain<strong>${formatNumber(totals.unrealized_gain,2)}</strong></div><div class="portfolio-summary-card">Dividends<strong>${formatNumber(totals.dividends,2)}</strong></div><div class="portfolio-summary-card">Total Gain<strong>${formatNumber(totals.total_gain,2)}</strong></div>`;
    const sections = [['By Instrument',data.by_instrument],['By Asset Type',data.by_asset_type],['By Sector',data.by_sector],['By Country',data.by_country]];
    panel.innerHTML = sections.map(([title, rows], index) => `<h3>${title}</h3><div class="portfolio-table-wrap"><table class="portfolio-table"><thead><tr><th>${title.replace('By ','')}</th><th>Realized Gain</th><th>Unrealized Gain</th><th>Dividends</th><th>Total Gain</th></tr></thead><tbody>${(rows || []).length ? rows.map(row => `<tr><td>${escapeHtml(row.name)}</td><td>${formatNumber(row.realized_gain,2)}</td><td>${formatNumber(row.unrealized_gain,2)}</td><td>${formatNumber(row.dividends,2)}</td><td>${formatNumber(row.total_gain,2)}</td></tr>`).join('') : '<tr><td colspan="5">No portfolio activity.</td></tr>'}</tbody></table></div>`).join('') + `<div class="company-note">${escapeHtml(data.method)}</div>`;
    panel.classList.remove('hidden');
    status.textContent = `${(data.instruments || []).length} instruments included. Values use each instrument’s reported currency; the total combines currencies and is not converted.`;
  } catch (error) {
    status.textContent = error.message || 'Unable to load performance attribution.';
  }
}

async function loadPortfolioPerformanceChart() {
  const period = document.getElementById('portfolioPerformancePeriod').value;
  const countrySelect = document.getElementById('portfolioPerformanceCountry');
  if (!countrySelect.dataset.initialized) {
    countrySelect.value = document.getElementById('country')?.value || 'US';
    countrySelect.dataset.initialized = 'true';
    document.getElementById('portfolioPerformanceBaseCurrency').value = ({US:'USD',IN:'INR',CA:'CAD'})[countrySelect.value] || 'USD';
  }
  const country = countrySelect.value;
  const baseCurrency = document.getElementById('portfolioPerformanceBaseCurrency').value;
  const status = document.getElementById('portfolioPerformanceStatus');
  const wrap = document.getElementById('portfolioPerformanceChartWrap');
  const svg = document.getElementById('portfolioPerformanceChart');
  try {
    status.textContent = 'Loading portfolio history and benchmark…';
    const response = await fetch(`/api/portfolio/performance-chart?period=${encodeURIComponent(period)}&country=${encodeURIComponent(country)}&base_currency=${encodeURIComponent(baseCurrency)}`, {redirect:'follow'});
    const data = await response.json();
    if (!response.ok || !data.success) throw new Error(data.message || 'Historical performance is unavailable.');
    const points = Array.isArray(data.points) ? data.points : [];
    if (!points.length) throw new Error('No historical prices are available for this period.');
    const left=58,right=790,top=22,bottom=274;
    const values=points.flatMap(point=>[point.portfolio_change_percent,point.benchmark_change_percent]).filter(value=>value!==null&&Number.isFinite(Number(value))).map(Number);
    let min=Math.min(0,...values),max=Math.max(0,...values);
    if(min===max){min-=1;max+=1;}
    const x=index=>left+(right-left)*(points.length<2?0:index/(points.length-1));
    const y=value=>bottom-(Number(value)-min)/(max-min)*(bottom-top);
    const makePath=key=>points.map((point,index)=>({point,index})).filter(item=>item.point[key]!==null&&Number.isFinite(Number(item.point[key]))).map(({point,index},pathIndex)=>`${pathIndex?'L':'M'}${x(index).toFixed(1)},${y(point[key]).toFixed(1)}`).join(' ');
    const zeroY=y(0);
    svg.innerHTML=`<line x1="${left}" y1="${zeroY}" x2="${right}" y2="${zeroY}" stroke="#94a3b8" stroke-dasharray="4 4"/><line x1="${left}" y1="${top}" x2="${left}" y2="${bottom}" stroke="#94a3b8"/><line x1="${left}" y1="${bottom}" x2="${right}" y2="${bottom}" stroke="#94a3b8"/><text x="4" y="${top+4}" font-size="12" fill="currentColor">${max.toFixed(1)}%</text><text x="4" y="${bottom}" font-size="12" fill="currentColor">${min.toFixed(1)}%</text><path d="${makePath('portfolio_change_percent')}" fill="none" stroke="#2563eb" stroke-width="3"/><path d="${makePath('benchmark_change_percent')}" fill="none" stroke="#f97316" stroke-width="3"/><text x="${left}" y="307" font-size="12" fill="currentColor">${escapeHtml(points[0].date)}</text><text x="${right}" y="307" text-anchor="end" font-size="12" fill="currentColor">${escapeHtml(points[points.length-1].date)}</text>`;
    wrap.classList.remove('hidden');
    document.getElementById('portfolioPerformanceMethod').textContent = data.method || '';
    status.textContent = `${points.length} daily points · Values in ${data.base_currency} · Benchmark: ${data.benchmark}.`;
  } catch (error) {
    status.textContent = error.message || 'Unable to load portfolio performance.';
  }
}

async function loadCompanyWatchlistNews() {
  const sequence = ++companyNewsRequestSequence;
  const country = document.getElementById('companyNewsCountry').value || 'ALL';
  const symbolSelect = document.getElementById('companyNewsSymbol');
  const sectorSelect = document.getElementById('companyNewsSector');
  const status = document.getElementById('companyWatchlistNewsStatus');
  const feed = document.getElementById('companyWatchlistNewsFeed');
  const params = new URLSearchParams({country, symbol:symbolSelect.value, sector:sectorSelect.value, limit:'40'});
  try {
    status.textContent = 'Loading recent company news…';
    const response = await fetch(`/api/company-watchlist-news?${params}`, {redirect:'follow'});
    const data = await response.json();
    if (sequence !== companyNewsRequestSequence) return;
    if (!response.ok || !data.success) throw new Error(data.message || 'Unable to load company news.');
    const selectedSymbol = symbolSelect.value;
    const symbols = [...new Map((data.instruments || []).map(item => [item.symbol, item])).values()];
    symbolSelect.innerHTML = '<option value="">All instruments</option>' + symbols.map(item => `<option value="${escapeHtml(item.symbol)}">${escapeHtml(item.country)} · ${escapeHtml(item.symbol)} · ${escapeHtml(item.name)}</option>`).join('');
    symbolSelect.value = symbols.some(item => item.symbol === selectedSymbol) ? selectedSymbol : '';
    const selectedSector = sectorSelect.value;
    sectorSelect.innerHTML = '<option value="">All sectors</option>' + (data.sectors || []).map(item => `<option value="${escapeHtml(item)}">${escapeHtml(item)}</option>`).join('');
    sectorSelect.value = (data.sectors || []).includes(selectedSector) ? selectedSector : '';
    const rows = Array.isArray(data.news) ? data.news : [];
    feed.innerHTML = rows.length ? rows.map(item => `<article class="company-news-item"><div class="company-news-meta">${escapeHtml(item.country)} · ${escapeHtml(item.symbol)} · ${escapeHtml(item.sector)}${item.publisher ? ` · ${escapeHtml(item.publisher)}` : ''}${item.published_at ? ` · ${escapeHtml(item.published_at)}` : ''}</div><a href="${escapeHtml(item.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(item.title)}</a>${item.summary ? `<p>${escapeHtml(item.summary)}</p>` : ''}</article>`).join('') : '<div class="portfolio-empty">No recent news found for the selected watchlist instruments.</div>';
    const suffix = data.truncated ? ' Only the first 20 matching instruments were searched; filter by country, sector, or symbol to narrow results.' : '';
    status.textContent = `${rows.length} headlines from ${data.scanned_symbols || 0} tracked instruments.${suffix}`;
  } catch (error) {
    if (sequence === companyNewsRequestSequence) status.textContent = error.message || 'Unable to load company news.';
  }
}
async function loadEmailPreferences() {
  try {
    const response = await fetch('/api/alert-preferences', {redirect:'follow'});
    const data = await response.json();
    if (!response.ok || !data.success) return;
    const preferences = data.preferences || {};
    const digestSelect = document.getElementById('dailyDigestInstruments');
    const selectedDigestKeys = new Set(preferences.daily_digest_instrument_keys || []);
    if (digestSelect) {
      digestSelect.innerHTML = (data.watchlist_instruments || []).map(item => `<option value="${escapeHtml(item.key)}" ${selectedDigestKeys.has(item.key) ? 'selected' : ''}>${escapeHtml(item.country)} · ${escapeHtml(item.instrument_type)} · ${escapeHtml(item.symbol)} — ${escapeHtml(item.name)}</option>`).join('');
      digestSelect.onchange = limitDigestSelection;
    }
    document.getElementById('emailAlertsEnabled').value = preferences.enabled === false ? 'false' : 'true';
    document.getElementById('watchlistAlertsEnabled').value = preferences.watchlist_alerts_enabled === true ? 'true' : 'false';
    document.getElementById('watchlistAlertThreshold').value = preferences.watchlist_alert_threshold || 5;
    document.getElementById('emailPreferencesTimezone').value = preferences.timezone || 'America/New_York';
    document.getElementById('emailQuietStart').value = preferences.quiet_start || '22:00';
    document.getElementById('emailQuietEnd').value = preferences.quiet_end || '07:00';
    document.getElementById('emailPreferencesFrequency').value = preferences.frequency || 'instant';
    document.getElementById('dailyDigestEnabled').value = preferences.daily_digest_enabled === true ? 'true' : 'false';
    document.getElementById('dailyDigestTime').value = preferences.daily_digest_time || '08:00';
    document.getElementById('weeklySummaryEnabled').value = preferences.weekly_summary_enabled === true ? 'true' : 'false';
    document.getElementById('monthlySummaryEnabled').value = preferences.monthly_summary_enabled === true ? 'true' : 'false';
    document.getElementById('oncePerAlertPerDay').value = preferences.once_per_alert_per_day === false ? 'false' : 'true';
    document.getElementById('maxAlertEmailsPerDay').value = preferences.max_alert_emails_per_day || 20;
    updateDigestSelectionCount();
  } catch (error) {
    document.getElementById('emailPreferencesStatus').textContent = 'Unable to load email preferences.';
  }
}

function limitDigestSelection() {
  const select = document.getElementById('dailyDigestInstruments');
  const selected = [...select.options].filter(option => option.selected);
  if (selected.length > 10) selected[selected.length - 1].selected = false;
  updateDigestSelectionCount();
}

function updateDigestSelectionCount() {
  const select = document.getElementById('dailyDigestInstruments');
  const count = select ? [...select.options].filter(option => option.selected).length : 0;
  const status = document.getElementById('dailyDigestSelectionCount');
  if (status) status.textContent = `${count} selected. Choose 5–10 instruments across your US, Canada, and India watchlists.`;
}

async function saveEmailPreferences(event) {
  event.preventDefault();
  const payload = {
    enabled: document.getElementById('emailAlertsEnabled').value === 'true',
    watchlist_alerts_enabled: document.getElementById('watchlistAlertsEnabled').value === 'true',
    watchlist_alert_threshold: document.getElementById('watchlistAlertThreshold').value,
    timezone: document.getElementById('emailPreferencesTimezone').value,
    quiet_start: document.getElementById('emailQuietStart').value,
    quiet_end: document.getElementById('emailQuietEnd').value,
    frequency: document.getElementById('emailPreferencesFrequency').value,
    daily_digest_enabled: document.getElementById('dailyDigestEnabled').value === 'true',
    daily_digest_time: document.getElementById('dailyDigestTime').value,
    daily_digest_instrument_keys: [...document.getElementById('dailyDigestInstruments').selectedOptions].map(option => option.value),
    weekly_summary_enabled: document.getElementById('weeklySummaryEnabled').value === 'true',
    monthly_summary_enabled: document.getElementById('monthlySummaryEnabled').value === 'true',
    once_per_alert_per_day: document.getElementById('oncePerAlertPerDay').value === 'true',
    max_alert_emails_per_day: document.getElementById('maxAlertEmailsPerDay').value,
  };
  try {
    const response = await fetch('/api/alert-preferences', {
      method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(payload)
    });
    const data = await response.json();
    document.getElementById('emailPreferencesStatus').textContent = data.message || (data.success ? 'Saved.' : 'Unable to save preferences.');
  } catch (error) {
    document.getElementById('emailPreferencesStatus').textContent = 'Unable to save email preferences.';
  }
}

async function loadAlertHistory() {
  const panel = document.getElementById('alertHistoryPanel');
  const status = document.getElementById('emailPreferencesStatus');
  const tbody = document.querySelector('#alertHistoryTable tbody');
  try {
    const response = await fetch('/api/alert-history?limit=100', {redirect:'follow'});
    const data = await response.json();
    if (!response.ok || !data.success) throw new Error(data.message || 'Unable to load history.');
    const rows = Array.isArray(data.history) ? data.history : [];
    tbody.innerHTML = rows.length ? rows.map(item => `<tr><td>${escapeHtml(item.sent_at)}</td><td>${escapeHtml(item.category)}</td><td>${escapeHtml(item.subject)}</td><td>${escapeHtml(item.preview || '')}</td><td>${escapeHtml(item.status)}</td></tr>`).join('') : '<tr><td colspan="5"><div class="portfolio-empty">No delivered alerts or notifications yet.</div></td></tr>';
    panel.classList.remove('hidden');
    status.textContent = `Showing ${rows.length} recent delivered notifications.`;
  } catch (error) {
    status.textContent = 'Unable to load alert history.';
  }
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', () => loadCompanyWatchlistNews(), {once:true});
} else {
  setTimeout(() => loadCompanyWatchlistNews(), 0);
}
