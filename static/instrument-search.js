let instrumentSearchTimers = {};
let instrumentSearchSequences = {};

function hasActiveInstrumentSearchFilters() {
  return ['instrumentExchangeFilter', 'instrumentSectorFilter', 'instrumentMarketCapFilter', 'instrumentMovementFilter']
    .some(id => Boolean(document.getElementById(id)?.value)) ||
    (document.getElementById('instrumentSortFilter')?.value || 'relevance') !== 'relevance';
}

async function searchInstruments(type, query, limit = 50) {
  const country = document.getElementById('country')?.value || 'US';
  const exchange = document.getElementById('instrumentExchangeFilter')?.value || '';
  const sector = document.getElementById('instrumentSectorFilter')?.value || '';
  const marketCap = document.getElementById('instrumentMarketCapFilter')?.value || '';
  const movement = document.getElementById('instrumentMovementFilter')?.value || '';
  const sort = document.getElementById('instrumentSortFilter')?.value || 'relevance';
  try {
    const response = await fetch(`/api/instrument-search?country=${encodeURIComponent(country)}&instrument_type=${encodeURIComponent(type)}&q=${encodeURIComponent(query)}&exchange=${encodeURIComponent(exchange)}&sector=${encodeURIComponent(sector)}&market_cap=${encodeURIComponent(marketCap)}&movement=${encodeURIComponent(movement)}&sort=${encodeURIComponent(sort)}&limit=${limit}`, {redirect:'follow'});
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
  if (!query && !hasActiveInstrumentSearchFilters()) { instrumentSearchSequences[type] = (instrumentSearchSequences[type] || 0) + 1; results.innerHTML = ''; return; }
  if (instrumentSearchTimers[type]) clearTimeout(instrumentSearchTimers[type]);
  const searchSequence = Date.now();
  instrumentSearchSequences[type] = searchSequence;
  instrumentSearchTimers[type] = setTimeout(async () => {
    const sequence = ++instrumentSearchSequences[type];
    const data = await searchInstruments(type, query);
    if (sequence !== instrumentSearchSequences[type] || input.value.trim() !== query) return;
    const records = Array.isArray(data.results) ? data.results : (Array.isArray(data.records) ? data.records : []);
    if (!data.success || !records.length) {
      results.innerHTML = `<div class="portfolio-search-empty">${query ? 'No relevant matches found.' : 'No instruments match these filters.'}</div>`;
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

function refreshInstrumentSearchFilters() {
  scheduleInstrumentSearch('Stock');
  scheduleInstrumentSearch('ETF');
}

function clearInstrumentSearchFilters() {
  ['instrumentExchangeFilter','instrumentSectorFilter','instrumentMarketCapFilter','instrumentMovementFilter','instrumentSortFilter'].forEach(id => {
    const select = document.getElementById(id);
    if (select) select.value = id === 'instrumentSortFilter' ? 'relevance' : '';
  });
  refreshInstrumentSearchFilters();
}
