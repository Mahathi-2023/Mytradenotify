let instrumentActivitySequence = 0;
let instrumentFavorites = [];

function selectedInstrumentType() {
  return typeof isEtfSelection === 'function' && isEtfSelection() ? 'ETF' : 'Stock';
}

function selectedInstrumentName(type) {
  const select = document.getElementById(type === 'ETF' ? 'etfSymbol' : 'stockSymbol');
  const option = select?.options[select.selectedIndex];
  return option ? option.text.replace(/\s*\([^)]*\)\s*$/, '').trim() : getSelectedSymbol();
}

function renderInstrumentActivitySelect(selectId, items, emptyText) {
  const select = document.getElementById(selectId);
  if (!select) return;
  select.innerHTML = '';
  const placeholder = new Option(items.length ? `Choose ${selectId === 'instrumentFavoritesSelect' ? 'favorite' : 'recent instrument'}` : emptyText, '');
  select.add(placeholder);
  items.forEach(item => {
    const label = `${item.instrument_type} · ${item.name || item.symbol} (${item.symbol})`;
    select.add(new Option(label, item.key));
  });
}

function refreshInstrumentFavoriteButton() {
  const button = document.getElementById('instrumentFavoriteButton');
  const alertButton = document.getElementById('favoritePriceAlertButton');
  if (!button) return;
  const symbol = typeof getSelectedSymbol === 'function' ? getSelectedSymbol() : '';
  if (!symbol) {
    button.disabled = true;
    button.textContent = '☆ Add favorite';
    button.setAttribute('aria-pressed', 'false');
    if (alertButton) alertButton.disabled = true;
    return;
  }
  const country = document.getElementById('country')?.value || 'US';
  const type = selectedInstrumentType();
  const isFavorite = instrumentFavorites.some(item => item.country === country && item.instrument_type === type && item.symbol === symbol);
  button.disabled = false;
  button.textContent = isFavorite ? '★ Remove favorite' : '☆ Add favorite';
  button.setAttribute('aria-pressed', String(isFavorite));
  if (alertButton) alertButton.disabled = !isFavorite;
}

function openFavoritePriceAlert() {
  const selected = typeof getSelectedInstrument === 'function' ? getSelectedInstrument() : null;
  const country = document.getElementById('country')?.value || 'US';
  if (!selected || !instrumentFavorites.some(item => item.country === country && item.instrument_type === selected.instrument_type && item.symbol === selected.symbol)) return;

  const panel = document.getElementById('portfolioPanel');
  if (panel?.classList.contains('hidden')) togglePortfolioPanel();
  const alertTab = Array.from(document.querySelectorAll('.portfolio-tab')).find(button => button.getAttribute('onclick')?.includes("'custom-price-alerts'"));
  togglePortfolioTab(alertTab, 'custom-price-alerts');

  document.getElementById('customPriceAlertInstrumentType').value = selected.instrument_type;
  document.getElementById('customPriceAlertSymbol').value = selected.symbol;
  document.getElementById('customPriceAlertName').value = selected.name;
  document.getElementById('customPriceAlertForm').classList.remove('hidden');
  document.getElementById('customPriceAlertTargetPrice').focus();
}

async function loadInstrumentActivity(country) {
  const selectedCountry = country || document.getElementById('country')?.value || 'US';
  const sequence = ++instrumentActivitySequence;
  try {
    const response = await fetch(`/api/instrument-activity?country=${encodeURIComponent(selectedCountry)}`, {headers:{'Accept':'application/json'}, redirect:'follow'});
    const data = await response.json();
    if (sequence !== instrumentActivitySequence || selectedCountry !== (document.getElementById('country')?.value || 'US')) return;
    if (!response.ok || !data.success) throw new Error(data.message || 'Unable to load favorites and recent instruments.');
    instrumentFavorites = Array.isArray(data.favorites) ? data.favorites : [];
    renderInstrumentActivitySelect('instrumentFavoritesSelect', instrumentFavorites, 'No favorites for this country');
    renderInstrumentActivitySelect('recentInstrumentsSelect', Array.isArray(data.recently_viewed) ? data.recently_viewed : [], 'No recent instruments for this country');
    const status = document.getElementById('instrumentActivityStatus');
    if (status) status.textContent = '';
    refreshInstrumentFavoriteButton();
  } catch (error) {
    if (sequence !== instrumentActivitySequence) return;
    const status = document.getElementById('instrumentActivityStatus');
    if (status) status.textContent = 'Favorites and recent instruments unavailable.';
  }
}

async function recordInstrumentView(country, type, symbol, name) {
  if (!symbol) return;
  try {
    await fetch('/api/instrument-activity', {
      method:'POST', headers:{'Content-Type':'application/json'},
      body:JSON.stringify({country, instrument_type:type, symbol, name}),
    });
    await loadInstrumentActivity(country);
  } catch (error) {
    const status = document.getElementById('instrumentActivityStatus');
    if (status) status.textContent = 'Could not save this recent instrument.';
  }
}

async function toggleSelectedInstrumentFavorite() {
  const symbol = typeof getSelectedSymbol === 'function' ? getSelectedSymbol() : '';
  if (!symbol) return;
  const country = document.getElementById('country')?.value || 'US';
  const type = selectedInstrumentType();
  const isFavorite = instrumentFavorites.some(item => item.country === country && item.instrument_type === type && item.symbol === symbol);
  const method = isFavorite ? 'DELETE' : 'POST';
  const status = document.getElementById('instrumentActivityStatus');
  try {
    const response = await fetch('/api/instrument-activity/favorites', {
      method, headers:{'Content-Type':'application/json'},
      body:JSON.stringify({country, instrument_type:type, symbol, name:selectedInstrumentName(type)}),
    });
    const data = await response.json();
    if (!response.ok || !data.success) throw new Error(data.message || 'Unable to update favorite.');
    if (status) status.textContent = data.message || 'Favorites updated.';
    await loadInstrumentActivity(country);
  } catch (error) {
    if (status) status.textContent = error.message || 'Unable to update favorite.';
  }
}

async function openInstrumentActivityItem(select) {
  const value = select?.value || '';
  if (!value) return;
  const [country, type, symbol] = value.split(':');
  const option = select.options[select.selectedIndex];
  const name = option ? option.text.replace(/^[^·]+·\s*/, '').replace(/\s*\([^)]*\)\s*$/, '').trim() : symbol;
  if (!country || !['US', 'CA', 'IN'].includes(country) || !['Stock', 'ETF'].includes(type) || !symbol) return;
  if ((document.getElementById('country')?.value || 'US') !== country) {
    setCountry(country);
    await Promise.all([loadStocks(country), loadEtfs(country)]);
  }
  const target = document.getElementById(type === 'ETF' ? 'etfSymbol' : 'stockSymbol');
  if (!target) return;
  const other = document.getElementById(type === 'ETF' ? 'stockSymbol' : 'etfSymbol');
  if (other) other.value = '';
  if (!Array.from(target.options).some(item => item.value === symbol)) target.add(new Option(`${name} (${symbol})`, symbol));
  target.value = symbol;
  target.dispatchEvent(new Event('change', {bubbles:true}));
  select.value = '';
}

function initInstrumentActivity() {
  const stock = document.getElementById('stockSymbol');
  const etf = document.getElementById('etfSymbol');
  stock?.addEventListener('change', () => {
    const symbol = stock.value;
    if (symbol) recordInstrumentView(document.getElementById('country')?.value || 'US', 'Stock', symbol, selectedInstrumentName('Stock'));
    else refreshInstrumentFavoriteButton();
  });
  etf?.addEventListener('change', () => {
    const symbol = etf.value;
    if (symbol) recordInstrumentView(document.getElementById('country')?.value || 'US', 'ETF', symbol, selectedInstrumentName('ETF'));
    else refreshInstrumentFavoriteButton();
  });
  loadInstrumentActivity();
}

initInstrumentActivity();
