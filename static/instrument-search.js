let instrumentSearchTimers = {};

async function searchInstruments(type, query, limit = 50) {
  const country = document.getElementById('country')?.value || 'US';
  try {
    const response = await fetch(`/api/instrument-search?country=${encodeURIComponent(country)}&instrument_type=${encodeURIComponent(type)}&q=${encodeURIComponent(query)}&limit=${limit}`, {redirect:'follow'});
    return await response.json();
  } catch (error) {
    return {success:false, records:[], results:[]};
  }
}

function scheduleInstrumentSearch(type) {
  const inputId = type === 'Stock' ? 'stockSearchInput' : 'etfSearchInput';
  const resultsId = type === 'Stock' ? 'stockSearchResults' : 'etfSearchResults';
  const input = document.getElementById(inputId);
  const results = document.getElementById(resultsId);
  if (!input || !results) return;
  const query = input.value.trim();
  if (!query) { results.innerHTML = ''; return; }
  if (instrumentSearchTimers[type]) clearTimeout(instrumentSearchTimers[type]);
  instrumentSearchTimers[type] = setTimeout(async () => {
    const data = await searchInstruments(type, query);
    const records = Array.isArray(data.results) ? data.results : (Array.isArray(data.records) ? data.records : []);
    if (!data.success || !records.length) {
      results.innerHTML = '<div style="padding:8px;color:#64748b">No relevant matches found.</div>';
      return;
    }
    results.innerHTML = records.map(item => {
      const name = item.name || item.symbol;
      return `<div class="portfolio-search-result" onclick="selectInstrument('${escapeHtml(item.symbol)}','${type}','${escapeHtml(name)}')"><div class="portfolio-search-result-main"><div class="portfolio-search-result-name">${escapeHtml(name)}</div><div class="portfolio-search-result-symbol">${escapeHtml(item.symbol)}</div></div><div class="portfolio-search-add" onclick="event.stopPropagation(); addToWatchlistFromSearch('${escapeHtml(item.symbol)}','${type}','${escapeHtml(name)}')">+</div></div>`;
    }).join('');
  }, 300);
}

function selectInstrument(symbol, type, name) {
  const stockSelect = document.getElementById('stockSymbol');
  const etfSelect = document.getElementById('etfSymbol');
  if (!symbol) return;
  if (type === 'Stock' && stockSelect) {
    if (!Array.from(stockSelect.options).some(option => option.value === symbol)) stockSelect.add(new Option(`${name || symbol} (${symbol})`, symbol));
    stockSelect.value = symbol;
    stockSelect.dispatchEvent(new Event('change', {bubbles:true}));
  } else if (type === 'ETF' && etfSelect) {
    if (!Array.from(etfSelect.options).some(option => option.value === symbol)) etfSelect.add(new Option(`${name || symbol} (${symbol})`, symbol));
    etfSelect.value = symbol;
    etfSelect.dispatchEvent(new Event('change', {bubbles:true}));
  }
  const input = document.getElementById(type === 'Stock' ? 'stockSearchInput' : 'etfSearchInput');
  const results = document.getElementById(type === 'Stock' ? 'stockSearchResults' : 'etfSearchResults');
  if (input) input.value = name || symbol;
  if (results) results.innerHTML = '';
}

async function addToWatchlistFromSearch(symbol, type, name) {
  const country = document.getElementById('country')?.value || 'US';
  const response = await fetch('/api/watchlist', {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({country,instrument_type:type,symbol,name})});
  const data = await response.json();
  document.getElementById('watchlistStatus').textContent = data.message || (data.success ? 'Saved.' : 'Unable to save.');
  if (data.success) loadWatchlistPortfolio(country);
}
