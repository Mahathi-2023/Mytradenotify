let portfolioLoadSequence=0;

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
async function loadEmailPreferences() {
  try {
    const response = await fetch('/api/alert-preferences', {redirect:'follow'});
    const data = await response.json();
    if (!response.ok || !data.success) return;
    const preferences = data.preferences || {};
    document.getElementById('emailAlertsEnabled').value = preferences.enabled === false ? 'false' : 'true';
    document.getElementById('emailPreferencesTimezone').value = preferences.timezone || 'America/New_York';
    document.getElementById('emailQuietStart').value = preferences.quiet_start || '22:00';
    document.getElementById('emailQuietEnd').value = preferences.quiet_end || '07:00';
    document.getElementById('emailPreferencesFrequency').value = preferences.frequency || 'instant';
    document.getElementById('oncePerAlertPerDay').value = preferences.once_per_alert_per_day === false ? 'false' : 'true';
    document.getElementById('maxAlertEmailsPerDay').value = preferences.max_alert_emails_per_day || 20;
  } catch (error) {
    document.getElementById('emailPreferencesStatus').textContent = 'Unable to load email preferences.';
  }
}

async function saveEmailPreferences(event) {
  event.preventDefault();
  const payload = {
    enabled: document.getElementById('emailAlertsEnabled').value === 'true',
    timezone: document.getElementById('emailPreferencesTimezone').value,
    quiet_start: document.getElementById('emailQuietStart').value,
    quiet_end: document.getElementById('emailQuietEnd').value,
    frequency: document.getElementById('emailPreferencesFrequency').value,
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
