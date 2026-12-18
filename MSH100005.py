DASHBOARD_TEMPLATE = r'''

<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>My Trade Notify</title>
  <script src="/static/theme.js"></script>
  <link rel="stylesheet" href="/static/dashboard.css">
</head>
<body>
  <main data-account-preference-key="{{ account_preferences_key|default('default') }}">
    <h1>My Trade Notify Production Dashboard</h1>
    <div class="header-bar">
      <div>
        <div class="account-name">{{ account_name }}</div>
        <div class="service-meta dashboard-service-meta">
          <div><strong>Service:</strong> <span id="serviceStatus">Loading...</span></div>
          <div><strong>Started At:</strong> <span id="startedAt">Loading...</span></div>
        </div>
      </div>
      <div class="header-actions">
        <div class="country-row">
          <label for="country" class="dashboard-strong-label">Country:</label>
          <select id="country" onchange="setCountry(this.value)" class="country-select">
            {% for country in country_options %}
            <option value="{{ country.code }}"{% if selected_country == country.code or (not selected_country and country.code == 'US') %} selected{% endif %}>{{ country.name }}</option>
            {% endfor %}
          </select>
        </div>
        <div class="header-buttons">
          <button type="button" class="portfolio-toggle" data-help="Manage your watchlist and portfolio." onclick="togglePortfolioPanel(this)">Watchlist &amp; Portfolio</button>
          <button class="feedback-toggle" data-help="Share feedback with admin by email." onclick="toggleFeedbackPanel(this)">Feedback</button>
          <button type="button" class="theme-toggle" id="themeToggleButton" aria-label="Switch to dark theme" aria-pressed="false">Dark theme</button>
          <button type="button" class="power-button" data-help="Logoff" aria-label="Logoff" onclick="window.location.href='/logout'">⏻</button>
        </div>
      </div>
    </div>
    <div class="actions-wrap">
      <div class="actions">
        {% if account_role == 'admin' %}
        <button class="daily" data-help="Sends profit/loss report and a 30-day unusual-movement check." onclick="triggerAction('daily', this)">Send Daily Report</button>
        <button class="monthly" data-help="Sends the monthly profit/loss report." onclick="triggerAction('monthly', this)">Send Monthly Report</button>
        <button class="alert" data-help="Sends only the unusual-movement alert." onclick="triggerAction('alert', this)">Check 30-Day Alerts</button>
        <button class="live" data-help="Checks the latest 5-minute movement once." onclick="triggerAction('live-alert', this)">Check Live Alert</button>
        {% endif %}
      </div>
      <div id="actionResult"></div>
    </div>
    <div id="feedbackBox" class="feedback-box hidden">
      <div class="feedback-title">Share Feedback</div>
      <textarea id="feedbackText" placeholder="Write your feedback here..." oninput="updateFeedbackState()"></textarea>
      <div class="feedback-actions">
        <div class="feedback-meta" id="feedbackMeta">Type your feedback to enable Send.</div>
        <button id="feedbackSend" class="feedback-send" type="button" disabled onclick="sendFeedback(this)">Send</button>
      </div>
    </div>
    <div class="stock-row">
      <label for="stockSymbol" class="dashboard-strong-label">Stocks:</label>
      <select id="stockSymbol" onchange="onPrimaryStockChange()"></select>
      <div id="stockActiveTooltip" class="chart-hover-tooltip hidden"></div>
      <label for="etfSymbol" class="dashboard-strong-label">ETFs:</label>
      <select id="etfSymbol" onchange="onEtfChange()"><option value="">Select ETF</option></select>
      <div id="etfActiveTooltip" class="chart-hover-tooltip hidden"></div>
      <div id="bseRow" class="bse-row hidden">
        <label for="bseCategory" class="dashboard-strong-label">BSE:</label>
        <select id="bseCategory" onchange="onBseCategoryChange()"></select>
      </div>
      <div id="nseRow" class="bse-row hidden">
        <label for="nseCategory" class="dashboard-strong-label">NSE:</label>
        <select id="nseCategory" onchange="onNseCategoryChange()"></select>
      </div>
      <div id="nasdaqRow" class="bse-row hidden">
        <label for="nasdaqCategory" class="dashboard-strong-label">NASDAQ:</label>
        <select id="nasdaqCategory" onchange="onUsExchangeCategoryChange('NASDAQ')"></select>
      </div>
      <div id="nyseRow" class="bse-row hidden">
        <label for="nyseCategory" class="dashboard-strong-label">NYSE:</label>
        <select id="nyseCategory" onchange="onUsExchangeCategoryChange('NYSE')"></select>
      </div>
      <div id="nyseAmericanRow" class="bse-row hidden">
        <label for="nyseAmericanCategory" class="dashboard-strong-label">NYSE American:</label>
        <select id="nyseAmericanCategory" onchange="onUsExchangeCategoryChange('NYSE American')"></select>
      </div>
      <div id="tsxRow" class="bse-row hidden">
        <label for="tsxCategory" class="dashboard-strong-label">TSX:</label>
        <select id="tsxCategory" onchange="onCanadaExchangeCategoryChange('TSX')"></select>
      </div>
      <div id="tsxVentureRow" class="bse-row hidden">
        <label for="tsxVentureCategory" class="dashboard-strong-label">TSX Venture:</label>
        <select id="tsxVentureCategory" onchange="onCanadaExchangeCategoryChange('TSX Venture')"></select>
      </div>
      <div id="cseRow" class="bse-row hidden">
        <label for="cseCategory" class="dashboard-strong-label">CSE:</label>
        <select id="cseCategory" onchange="onCanadaExchangeCategoryChange('CSE')"></select>
      </div>
    </div>
    <section class="instrument-activity-panel" id="instrumentActivityPanel" aria-label="Favorites and recently viewed instruments">
      <button type="button" class="instrument-favorite-button" id="instrumentFavoriteButton" disabled onclick="toggleSelectedInstrumentFavorite()">☆ Add favorite</button>
      <button type="button" class="instrument-favorite-alert-button" id="favoritePriceAlertButton" disabled onclick="openFavoritePriceAlert()">Set price alert</button>
      <label for="instrumentFavoritesSelect">Favorites</label>
      <select id="instrumentFavoritesSelect" onchange="openInstrumentActivityItem(this)">
        <option value="">No favorites for this country</option>
      </select>
      <label for="recentInstrumentsSelect">Recently viewed</label>
      <select id="recentInstrumentsSelect" onchange="openInstrumentActivityItem(this)">
        <option value="">No recent instruments for this country</option>
      </select>
      <span class="instrument-activity-status" id="instrumentActivityStatus" aria-live="polite"></span>
    </section>
    <div id="stockDetails" class="stock-details hidden"></div>
    <div id="stockChartBox" class="stock-chart hidden">
      <div class="stock-chart-header">
        <div class="title" id="stockChartTitle">Stock Price Chart</div>
        <div class="stock-chart-controls">
          <label for="chartRange"><strong>Range:</strong></label>
          <select id="chartRange" onchange="loadStockHistory()">
            <option value="1d">1D</option>
            <option value="1w">1W</option>
            <option value="1mo" selected>1M</option>
            <option value="3mo">3M</option>
            <option value="6mo">6M</option>
            <option value="1y">1Y</option>
            <option value="5y">5Y</option>
          </select>
          <label for="chartInterval"><strong>Interval:</strong></label>
          <select id="chartInterval" onchange="loadStockHistory()">
            <option value="1m">1 Min</option>
            <option value="5m">5 Min</option>
            <option value="15m">15 Min</option>
            <option value="30m">30 Min</option>
            <option value="1h">1 Hour</option>
            <option value="1d" selected>1 Day</option>
            <option value="1wk">1 Week</option>
          </select>
          <label for="chartType"><strong>Chart Type:</strong></label>
          <select id="chartType" onchange="loadStockHistory()">
            <option value="line" selected>Line</option>
            <option value="candlestick">Candlestick</option>
          </select>
          <label><input id="chartSma20" type="checkbox" onchange="loadStockHistory()"> SMA 20</label>
          <label><input id="chartSma50" type="checkbox" onchange="loadStockHistory()"> SMA 50</label>
          <label><input id="chartSma200" type="checkbox" onchange="loadStockHistory()"> SMA 200</label>
          <label><input id="chartVolume" type="checkbox" onchange="loadStockHistory()"> Volume</label>
          <label><input id="chartVwap" type="checkbox" onchange="loadStockHistory()"> VWAP</label>
          <label><input id="chartBollinger" type="checkbox" onchange="loadStockHistory()"> Bollinger Bands</label>
          <label><input id="chartRsi" type="checkbox" onchange="loadStockHistory()"> RSI</label>
          <label><input id="chartCountryIndex" type="checkbox" onchange="loadStockHistory()"> Compare with country index</label>
        </div>
      </div>
      <div id="stockChartStatus">Select a stock to view chart data.</div>
      <div class="stock-chart-plot" id="stockChartPlot">
        <svg id="stockChartSvg" viewBox="0 0 760 240" preserveAspectRatio="none"></svg>
        <div id="chartHoverTooltip" class="chart-hover-tooltip hidden"></div>
      </div>
      <div id="stockChartMeta" class="chart-meta"></div>
      <div id="stockRsiBox" class="stock-rsi-box hidden">
        <div class="title">Relative Strength Index (14)</div>
        <svg id="stockRsiSvg" viewBox="0 0 900 180" preserveAspectRatio="none"></svg>
        <div id="stockRsiMeta" class="chart-meta"></div>
      </div>
    </div>
    <div id="companyInfoBox" class="company-info hidden">
      <div class="title" id="companyInfoTitle">Company Info</div>
      <div class="company-grid" id="companyInfoGrid"></div>
      <div id="etfFundInfo" class="hidden"></div>
      <button type="button" class="company-compare-button" id="companyCompareButton" onclick="loadCompanyPeerComparison()">Compare industry peers</button>
      <div id="companyPeerComparison" class="hidden"></div>
      <button type="button" class="company-compare-button" id="earningsAnnouncementButton" onclick="loadEarningsAnnouncement()">Load earnings announcement</button>
      <div id="earningsAnnouncementInfo" class="hidden"></div>
      <button type="button" class="company-compare-button" id="dividendDatesButton" onclick="loadDividendDates()">Load dividend dates</button>
      <div id="dividendDatesInfo" class="hidden"></div>
      <button type="button" class="company-compare-button" id="stockSplitsButton" onclick="loadStockSplits()">Load stock-split history</button>
      <div id="stockSplitsInfo" class="hidden"></div>
      <button type="button" class="company-compare-button" id="exchangeFilingsButton" onclick="loadExchangeFilings()">Load exchange filings</button>
      <div id="exchangeFilingsInfo" class="hidden"></div>
    </div>
    <div class="portfolio-panel hidden" id="portfolioPanel">
      <div class="portfolio-tabs">
        <button type="button" class="portfolio-tab active" onclick="togglePortfolioTab(this, 'watchlist')">Watchlist</button>
        <button type="button" class="portfolio-tab" onclick="togglePortfolioTab(this, 'portfolio')">Portfolio</button>
        <button type="button" class="portfolio-tab" onclick="togglePortfolioTab(this, 'alerts')">Percentage Alerts</button>
        <button type="button" class="portfolio-tab" onclick="togglePortfolioTab(this, 'volume-alerts')">Volume Alerts</button>
        <button type="button" class="portfolio-tab" onclick="togglePortfolioTab(this, 'breakout-alerts')">30-Day Breakouts</button>
        <button type="button" class="portfolio-tab" onclick="togglePortfolioTab(this, 'year-week-alerts')">52-Week High/Low Alerts</button>
        <button type="button" class="portfolio-tab" onclick="togglePortfolioTab(this, 'rsi-alerts')">RSI Alerts</button>
        <button type="button" class="portfolio-tab" onclick="togglePortfolioTab(this, 'custom-price-alerts')">Custom Price-Target Alerts</button>
        <button type="button" class="portfolio-tab" onclick="togglePortfolioTab(this, 'alert-preferences')">Email Preferences</button>
      </div>
      <div class="portfolio-content">
        <div class="portfolio-section" id="watchlistSection">
          <div class="portfolio-toolbar">
            <button type="button" class="portfolio-add-watchlist" onclick="addSelectedToWatchlist()">Add selected Stock / ETF</button>
          </div>
          <div class="portfolio-search-grid">
            <div class="portfolio-search-box">
              <label for="stockSearchInput">Search Stocks in this country</label>
              <input id="stockSearchInput" type="search" autocomplete="off" placeholder="Company name or stock symbol" oninput="scheduleInstrumentSearch('Stock')">
              <div id="stockSearchResults" class="portfolio-search-results"></div>
            </div>
            <div class="portfolio-search-box">
              <label for="etfSearchInput">Search ETFs in this country</label>
              <input id="etfSearchInput" type="search" autocomplete="off" placeholder="Fund name or ETF symbol" oninput="scheduleInstrumentSearch('ETF')">
              <div id="etfSearchResults" class="portfolio-search-results"></div>
            </div>
          </div>
          <div class="portfolio-search-filters">
            <label>Exchange
              <select id="instrumentExchangeFilter" onchange="refreshInstrumentSearchFilters()">
                <option value="">All exchanges</option><option value="NASDAQ">NASDAQ</option><option value="NYSE">NYSE</option><option value="NYSE American">NYSE American</option>
                <option value="NSE">NSE</option><option value="BSE">BSE</option><option value="TSX">TSX</option><option value="TSX Venture">TSX Venture</option><option value="CSE">CSE</option>
              </select>
            </label>
            <label>Sector
              <select id="instrumentSectorFilter" onchange="refreshInstrumentSearchFilters()">
                <option value="">All sectors</option><option value="Technology">Technology</option><option value="Financial Services">Financial Services</option>
                <option value="Healthcare">Healthcare</option><option value="Energy">Energy</option><option value="Industrials">Industrials</option>
                <option value="Consumer Cyclical">Consumer Cyclical</option><option value="Consumer Defensive">Consumer Defensive</option><option value="Real Estate">Real Estate</option>
                <option value="Utilities">Utilities</option><option value="Basic Materials">Basic Materials</option><option value="Communication Services">Communication Services</option><option value="Other">Other</option>
              </select>
            </label>
            <label>Market Cap
              <select id="instrumentMarketCapFilter" onchange="refreshInstrumentSearchFilters()">
                <option value="">Any market cap</option><option value="mega">Mega $200B+</option><option value="large">Large $10B–$200B</option>
                <option value="mid">Mid $2B–$10B</option><option value="small">Small $300M–$2B</option><option value="micro">Micro under $300M</option>
              </select>
            </label>
            <label>Price Movement
              <select id="instrumentMovementFilter" onchange="refreshInstrumentSearchFilters()">
                <option value="">Any movement</option><option value="gainers">Gainers</option><option value="decliners">Decliners</option>
                <option value="unchanged">Unchanged</option><option value="up_1pct">Up 1%+</option><option value="down_1pct">Down 1%+</option>
              </select>
            </label>
            <label>Sort By
              <select id="instrumentSortFilter" onchange="refreshInstrumentSearchFilters()">
                <option value="relevance">Relevance</option><option value="gain">Top gain</option>
                <option value="loss">Top loss</option><option value="volume">Highest volume</option>
                <option value="volatility">Highest volatility</option><option value="30d">30-day performance</option>
              </select>
            </label>
            <button type="button" class="portfolio-save" onclick="clearInstrumentSearchFilters()">Clear Filters</button>
          </div>
          <div class="portfolio-status" id="watchlistStatus"></div>
          <div class="portfolio-summary" id="watchlistSummary"></div>
          <div class="portfolio-table-wrap">
            <table class="portfolio-table" id="watchlistTable">
              <thead>
                <tr>
                  <th>Instrument</th><th>Symbol</th><th>Company / Fund</th><th>Country</th>
                  <th>Latest Price</th><th>Change</th><th>Change %</th><th>Action</th>
                </tr>
              </thead>
              <tbody></tbody>
            </table>
          </div>
        </div>
        <div class="portfolio-section hidden" id="portfolioSection">
          <div class="portfolio-toolbar">
            <button type="button" class="portfolio-add-transaction" onclick="toggleTransactionForm()">Add buy / sell / dividend</button>
          </div>
          <form class="portfolio-form hidden" id="transactionForm" onsubmit="savePortfolioTransaction(event)">
            <label>Transaction
              <select id="transactionType" required>
                <option value="buy">Buy</option>
                <option value="sell">Sell</option>
                <option value="dividend">Dividend</option>
              </select>
            </label>
            <label>Instrument
              <select id="transactionInstrumentType" required>
                <option value="Stock">Stock</option>
                <option value="ETF">ETF</option>
              </select>
            </label>
            <label>Symbol<input id="transactionSymbol" type="text" maxlength="40" placeholder="Use selected Stock / ETF" required></label>
            <label>Name<input id="transactionName" type="text" maxlength="200" placeholder="Optional name"></label>
            <label>Quantity<input id="transactionQuantity" type="number" min="0.00000001" step="any" value="1" required></label>
            <label id="transactionPriceLabel">Price / dividend per share<input id="transactionPrice" type="number" min="0" step="any" value="0" required></label>
            <label>Fees<input id="transactionFees" type="number" min="0" step="any" value="0"></label>
            <label>Date<input id="transactionDate" type="date" required></label>
            <button type="submit" class="portfolio-save">Save transaction</button>
          </form>
          <div class="portfolio-status" id="portfolioStatus"></div>
          <div class="portfolio-summary" id="portfolioSummary"></div>
          <h3>Holdings</h3>
          <div class="portfolio-table-wrap">
            <table class="portfolio-table" id="portfolioTable">
              <thead>
                <tr>
                  <th>Instrument</th><th>Symbol</th><th>Name</th><th>Country</th><th>Quantity</th>
                  <th>Average Cost</th><th>Cost Basis</th><th>Current Price</th><th>Market Value</th>
                  <th>Unrealized Gain</th><th>Gain %</th><th>Realized Gain</th><th>Allocation</th>
                </tr>
              </thead>
              <tbody></tbody>
            </table>
          </div>
          <h3>Transactions</h3>
          <div class="portfolio-table-wrap">
            <table class="portfolio-table" id="transactionTable">
              <thead>
                <tr>
                  <th>Date</th><th>Type</th><th>Instrument</th><th>Symbol</th><th>Name</th>
                  <th>Quantity</th><th>Price</th><th>Fees</th><th>Action</th>
                </tr>
              </thead>
              <tbody></tbody>
            </table>
          </div>
          <div class="portfolio-toolbar">
            <button type="button" class="portfolio-save" onclick="loadPerformanceAttribution()">Load Performance Attribution</button>
          </div>
          <div class="portfolio-status" id="performanceAttributionStatus"></div>
          <div class="portfolio-summary" id="performanceAttributionSummary"></div>
          <div id="performanceAttributionPanels" class="hidden"></div>
          <div class="portfolio-performance-chart">
            <h3>Portfolio Performance</h3>
            <div class="company-note">Compare cash-flow-adjusted portfolio returns with a dividend-aware country benchmark in your chosen base currency.</div>
            <div class="portfolio-toolbar">
              <label>Range<select id="portfolioPerformancePeriod"><option value="1mo">1 Month</option><option value="3mo">3 Months</option><option value="6mo">6 Months</option><option value="1y">1 Year</option><option value="5y">5 Years</option></select></label>
              <label>Benchmark Country<select id="portfolioPerformanceCountry"><option value="US">US · S&amp;P 500</option><option value="IN">India · NIFTY 50</option><option value="CA">Canada · S&amp;P/TSX Composite</option></select></label>
              <label>Base Currency<select id="portfolioPerformanceBaseCurrency"><option value="USD">USD</option><option value="CAD">CAD</option><option value="INR">INR</option></select></label>
              <button type="button" class="portfolio-save" onclick="loadPortfolioPerformanceChart()">Load Performance Chart</button>
            </div>
            <div class="portfolio-status" id="portfolioPerformanceStatus"></div>
            <div class="portfolio-performance-legend"><span>Portfolio value change</span><span>Benchmark price change</span></div>
            <div class="portfolio-performance-svg-wrap hidden" id="portfolioPerformanceChartWrap"><svg id="portfolioPerformanceChart" viewBox="0 0 800 320" role="img" aria-label="Portfolio and benchmark performance chart" preserveAspectRatio="none"></svg></div>
            <div class="company-note" id="portfolioPerformanceMethod"></div>
          </div>
        </div>
        <div class="portfolio-section hidden" id="alertsSection">
          <div class="portfolio-toolbar">
            <button type="button" class="portfolio-add-transaction" onclick="togglePercentageAlertForm()">Add Percentage Alert</button>
            <label>Rule View
              <select id="percentageAlertFilter" onchange="loadPercentageAlerts(document.getElementById('country')?.value||'US')">
                <option value="">All instruments</option>
                <option value="Stock">Stocks</option>
                <option value="ETF">ETFs</option>
              </select>
            </label>
          </div>
          <div class="portfolio-status" id="alertsStatus"></div>
          <div class="portfolio-summary" id="alertsSummary"></div>
          <div class="portfolio-table-wrap">
            <table class="portfolio-table" id="alertsTable">
              <thead>
                <tr>
                  <th>Instrument</th><th>Symbol</th><th>Company / Fund</th><th>Country</th>
                  <th>Alert Type</th><th>Alert Value</th><th>Action</th>
                </tr>
              </thead>
              <tbody></tbody>
            </table>
          </div>
          <form class="portfolio-form hidden" id="percentageAlertForm" onsubmit="savePercentageAlert(event)">
            <label>Instrument Type
              <select id="percentageAlertInstrumentType" onchange="updatePercentageAlertInstrument()">
                <option value="Stock">Stock</option>
                <option value="ETF">ETF</option>
              </select>
            </label>
            <label>Symbol<input id="percentageAlertSymbol" maxlength="40" placeholder="Selected stock or ETF symbol" required></label>
            <label>Name<input id="percentageAlertName" maxlength="200" placeholder="Instrument name"></label>
            <label>Move Threshold (%)<input id="percentageAlertThreshold" type="number" min="0.01" max="100" step="0.01" value="5" required></label>
            <label>Direction
              <select id="percentageAlertDirection">
                <option value="both">Gain or loss</option>
                <option value="gain">Gain only</option>
                <option value="loss">Loss only</option>
              </select>
            </label>
            <button type="submit" class="portfolio-save">Save alert</button>
          </form>
          <div class="portfolio-status" id="percentageAlertStatus"></div>
          <div class="portfolio-table-wrap">
            <table class="portfolio-table" id="percentageAlertTable">
              <thead>
                <tr><th>Instrument</th><th>Symbol</th><th>Name</th><th>Threshold</th><th>Direction</th><th>Enabled</th><th>Action</th></tr>
              </thead>
              <tbody></tbody>
            </table>
          </div>
        </div>
        <div class="portfolio-section hidden" id="volumeAlertsSection">
          <div class="portfolio-toolbar">
            <button type="button" class="portfolio-add-transaction" onclick="toggleVolumeAlertForm()">Add Volume Alert</button>
            <label>Rule View
              <select id="volumeAlertFilter" onchange="loadVolumeAlerts(document.getElementById('country')?.value||'US')">
                <option value="">All instruments</option>
                <option value="Stock">Stocks</option>
                <option value="ETF">ETFs</option>
              </select>
            </label>
          </div>
          <div class="portfolio-status" id="volumeAlertsStatus"></div>
          <div class="portfolio-summary" id="volumeAlertsSummary"></div>
          <div class="portfolio-table-wrap">
            <table class="portfolio-table" id="volumeAlertsTable">
              <thead>
                <tr>
                  <th>Instrument</th><th>Symbol</th><th>Company / Fund</th><th>Country</th>
                  <th>Alert Type</th><th>Alert Value</th><th>Action</th>
                </tr>
              </thead>
              <tbody></tbody>
            </table>
          </div>
          <form class="portfolio-form hidden" id="volumeAlertForm" onsubmit="saveVolumeAlert(event)">
            <label>Instrument Type
              <select id="volumeAlertInstrumentType" onchange="updateVolumeAlertInstrument()">
                <option value="Stock">Stock</option>
                <option value="ETF">ETF</option>
              </select>
            </label>
            <label>Symbol<input id="volumeAlertSymbol" maxlength="40" placeholder="Selected stock or ETF symbol" required></label>
            <label>Name<input id="volumeAlertName" maxlength="200" placeholder="Instrument name"></label>
            <label>Volume Multiplier (x)<input id="volumeAlertMultiplier" type="number" min="1" max="100" step="0.1" value="2" required></label>
            <button type="submit" class="portfolio-save">Save alert</button>
          </form>
          <div class="portfolio-status" id="volumeAlertStatus"></div>
          <div class="portfolio-table-wrap">
            <table class="portfolio-table" id="volumeAlertTable">
              <thead>
                <tr><th>Instrument</th><th>Symbol</th><th>Name</th><th>Multiplier</th><th>Enabled</th><th>Action</th></tr>
              </thead>
              <tbody></tbody>
            </table>
          </div>
        </div>
        <div class="portfolio-section hidden" id="breakoutAlertsSection">
          <div class="portfolio-toolbar">
            <button type="button" class="portfolio-add-transaction" onclick="toggleBreakoutAlertForm()">Add 30-Day Breakout Alert</button>
            <label>Rule View
              <select id="breakoutAlertFilter" onchange="loadBreakoutAlerts(document.getElementById('country')?.value||'US')">
                <option value="">All instruments</option>
                <option value="Stock">Stocks</option>
                <option value="ETF">ETFs</option>
              </select>
            </label>
          </div>
          <form class="portfolio-form hidden" id="breakoutAlertForm" onsubmit="saveBreakoutAlert(event)">
            <label>Instrument Type
              <select id="breakoutAlertInstrumentType">
                <option value="Stock">Stock</option>
                <option value="ETF">ETF</option>
              </select>
            </label>
            <label>Symbol<input id="breakoutAlertSymbol" maxlength="40" placeholder="Selected stock or ETF symbol" required></label>
            <label>Name<input id="breakoutAlertName" maxlength="200" placeholder="Instrument name"></label>
            <label>Breakout Direction
              <select id="breakoutAlertDirection">
                <option value="both">Up or down</option>
                <option value="up">Upward only</option>
                <option value="down">Downward only</option>
              </select>
            </label>
            <button type="submit" class="portfolio-save">Save alert</button>
          </form>
          <div class="portfolio-status" id="breakoutAlertStatus"></div>
          <div class="portfolio-table-wrap">
            <table class="portfolio-table" id="breakoutAlertTable">
              <thead>
                <tr><th>Instrument</th><th>Symbol</th><th>Name</th><th>Direction</th><th>Enabled</th><th>Action</th></tr>
              </thead>
              <tbody></tbody>
            </table>
          </div>
        </div>
        <div class="portfolio-section hidden" id="yearWeekAlertsSection">
          <div class="portfolio-toolbar">
            <button type="button" class="portfolio-add-transaction" onclick="toggleYearWeekAlertForm()">Add 52-Week High/Low Alert</button>
            <label>Rule View
              <select id="yearWeekAlertFilter" onchange="loadYearWeekAlerts(document.getElementById('country')?.value||'US')">
                <option value="">All instruments</option>
                <option value="Stock">Stocks</option>
                <option value="ETF">ETFs</option>
              </select>
            </label>
          </div>
          <form class="portfolio-form hidden" id="yearWeekAlertForm" onsubmit="saveYearWeekAlert(event)">
            <label>Instrument Type
              <select id="yearWeekAlertInstrumentType">
                <option value="Stock">Stock</option>
                <option value="ETF">ETF</option>
              </select>
            </label>
            <label>Symbol<input id="yearWeekAlertSymbol" maxlength="40" placeholder="Selected stock or ETF symbol" required></label>
            <label>Name<input id="yearWeekAlertName" maxlength="200" placeholder="Instrument name"></label>
            <label>Direction
              <select id="yearWeekAlertDirection">
                <option value="both">High or low</option>
                <option value="high">High only</option>
                <option value="low">Low only</option>
              </select>
            </label>
            <button type="submit" class="portfolio-save">Save alert</button>
          </form>
          <div class="portfolio-status" id="yearWeekAlertStatus"></div>
          <div class="portfolio-table-wrap">
            <table class="portfolio-table" id="yearWeekAlertTable">
              <thead>
                <tr><th>Instrument</th><th>Symbol</th><th>Name</th><th>Direction</th><th>Enabled</th><th>Action</th></tr>
              </thead>
              <tbody></tbody>
            </table>
          </div>
        </div>
        <div class="portfolio-section hidden" id="rsiAlertsSection">
          <div class="portfolio-toolbar">
            <button type="button" class="portfolio-add-transaction" onclick="toggleRsiAlertForm()">Add RSI Alert</button>
            <label>Rule View
              <select id="rsiAlertFilter" onchange="loadRsiAlerts(document.getElementById('country')?.value||'US')">
                <option value="">All instruments</option>
                <option value="Stock">Stocks</option>
                <option value="ETF">ETFs</option>
              </select>
            </label>
          </div>
          <form class="portfolio-form hidden" id="rsiAlertForm" onsubmit="saveRsiAlert(event)">
            <label>Instrument Type
              <select id="rsiAlertInstrumentType">
                <option value="Stock">Stock</option>
                <option value="ETF">ETF</option>
              </select>
            </label>
            <label>Symbol<input id="rsiAlertSymbol" maxlength="40" placeholder="Selected stock or ETF symbol" required></label>
            <label>Name<input id="rsiAlertName" maxlength="200" placeholder="Instrument name"></label>
            <label>RSI Condition
              <select id="rsiAlertCondition">
                <option value="above">RSI above threshold</option>
                <option value="below">RSI below threshold</option>
              </select>
            </label>
            <label>RSI Threshold (0–100)<input id="rsiAlertThreshold" type="number" min="0" max="100" step="0.1" value="70" required></label>
            <button type="submit" class="portfolio-save">Save alert</button>
          </form>
          <div class="portfolio-status" id="rsiAlertStatus"></div>
          <div class="portfolio-table-wrap">
            <table class="portfolio-table" id="rsiAlertTable">
              <thead>
                <tr><th>Instrument</th><th>Symbol</th><th>Name</th><th>Condition</th><th>Threshold</th><th>Enabled</th><th>Action</th></tr>
              </thead>
              <tbody></tbody>
            </table>
          </div>
        </div>
        <div class="portfolio-section hidden" id="customPriceAlertsSection">
          <div class="portfolio-toolbar">
            <button type="button" class="portfolio-add-transaction" onclick="toggleCustomPriceAlertForm()">Add Custom Price-Target Alert</button>
            <label>Rule View
              <select id="customPriceAlertFilter" onchange="loadCustomPriceAlerts(document.getElementById('country')?.value||'US')">
                <option value="">All instruments</option>
                <option value="Stock">Stocks</option>
                <option value="ETF">ETFs</option>
              </select>
            </label>
          </div>
          <form class="portfolio-form hidden" id="customPriceAlertForm" onsubmit="saveCustomPriceAlert(event)">
            <label>Instrument Type
              <select id="customPriceAlertInstrumentType">
                <option value="Stock">Stock</option>
                <option value="ETF">ETF</option>
              </select>
            </label>
            <label>Symbol<input id="customPriceAlertSymbol" maxlength="40" placeholder="Selected stock or ETF symbol" required></label>
            <label>Name<input id="customPriceAlertName" maxlength="200" placeholder="Instrument name"></label>
            <label>Condition
              <select id="customPriceAlertCondition">
                <option value="above">Latest close above target</option>
                <option value="below">Latest close below target</option>
              </select>
            </label>
            <label>Target Price<input id="customPriceAlertTargetPrice" type="number" min="0.00000001" step="any" value="100" required></label>
            <button type="submit" class="portfolio-save">Save alert</button>
          </form>
          <div class="portfolio-status" id="customPriceAlertStatus"></div>
          <div class="portfolio-table-wrap">
            <table class="portfolio-table" id="customPriceAlertTable">
              <thead>
                <tr><th>Instrument</th><th>Symbol</th><th>Name</th><th>Condition</th><th>Target Price</th><th>Enabled</th><th>Action</th></tr>
              </thead>
              <tbody></tbody>
            </table>
          </div>
        </div>
        <div class="portfolio-section hidden" id="emailPreferencesSection">
          <form class="portfolio-form" onsubmit="saveEmailPreferences(event)">
            <label>Email Alerts Enabled
              <select id="emailAlertsEnabled">
                <option value="true">Enabled</option>
                <option value="false">Disabled</option>
              </select>
            </label>
            <label>Watchlist Move Alerts
              <select id="watchlistAlertsEnabled">
                <option value="false">Disabled</option>
                <option value="true">Enabled</option>
              </select>
            </label>
            <label>Watchlist Move Threshold (%)<input id="watchlistAlertThreshold" type="number" min="0.1" max="100" step="0.1" value="5" required></label>
            <div class="company-note">Sends at most one email per watchlist instrument per market day after its daily move crosses this threshold. Quiet hours and your email limits still apply.</div>
            <label>Timezone
              <select id="emailPreferencesTimezone">
                <option value="America/New_York">America/New_York</option>
                <option value="America/Toronto">America/Toronto</option>
                <option value="Asia/Kolkata">Asia/Kolkata</option>
                <option value="Europe/London">Europe/London</option>
                <option value="UTC">UTC</option>
              </select>
            </label>
            <label>Quiet Hours Start<input id="emailQuietStart" type="time" value="22:00" required></label>
            <label>Quiet Hours End<input id="emailQuietEnd" type="time" value="07:00" required></label>
            <label>Once Per Alert Per Day
              <select id="oncePerAlertPerDay">
                <option value="true">Enabled</option>
                <option value="false">Disabled</option>
              </select>
            </label>
            <label>Maximum Alert Emails Per Day<input id="maxAlertEmailsPerDay" type="number" min="1" max="500" value="20" required></label>
            <label>Email Frequency
              <select id="emailPreferencesFrequency">
                <option value="instant">Instant</option>
                <option value="hourly">Hourly</option>
                <option value="daily">Daily</option>
              </select>
            </label>
            <label>Daily Portfolio Digest
              <select id="dailyDigestEnabled">
                <option value="false">Disabled</option>
                <option value="true">Enabled</option>
              </select>
            </label>
            <label>Digest Delivery Time<input id="dailyDigestTime" type="time" value="08:00" required></label>
            <label>Digest Watchlist Instruments (select 5–10)
              <select id="dailyDigestInstruments" multiple size="6" onchange="updateDigestSelectionCount()"></select>
            </label>
            <div class="company-note" id="dailyDigestSelectionCount">Choose 5–10 instruments from your watchlists across the US, Canada, and India. Delivery time uses the timezone selected above.</div>
            <label>Weekly Portfolio Summary
              <select id="weeklySummaryEnabled">
                <option value="false">Disabled</option>
                <option value="true">Enabled</option>
              </select>
            </label>
            <label>Monthly Portfolio Summary
              <select id="monthlySummaryEnabled">
                <option value="false">Disabled</option>
                <option value="true">Enabled</option>
              </select>
            </label>
            <div class="company-note">Weekly summaries cover the previous Monday–Sunday and are sent on Monday. Monthly summaries cover the previous calendar month and are sent on the first. Both use the delivery time above.</div>
            <button type="submit" class="portfolio-save">Save Email Preferences</button>
          </form>
          <div class="portfolio-status" id="emailPreferencesStatus"></div>
          <div class="portfolio-toolbar">
            <button type="button" class="portfolio-save" onclick="loadAlertHistory()">View Alert &amp; Notification History</button>
          </div>
          <div class="portfolio-table-wrap hidden" id="alertHistoryPanel">
            <table class="portfolio-table" id="alertHistoryTable">
              <thead><tr><th>Sent</th><th>Type</th><th>Subject</th><th>Preview</th><th>Status</th></tr></thead>
              <tbody></tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
    <div id="marketOverview" class="market-overview">
      <div class="market-overview-loading">Loading index movements...</div>
    </div>
    <section id="upcomingEventsPanel" class="market-index-card market-section-spacing">
      <h3>Upcoming Corporate Events</h3>
      <div class="company-note">Earnings and dividend dates for this country's watchlist and open portfolio holdings, over the next 90 days.</div>
      <button type="button" id="upcomingEventsButton" class="upcoming-events-button" onclick="loadUpcomingEventsCalendar()">Load events calendar</button>
      <div id="upcomingEventsCalendar" class="hidden"></div>
    </section>
    <section id="companyWatchlistNewsPanel" class="market-index-card market-section-spacing">
      <h3>Company &amp; Watchlist News</h3>
      <div class="company-note">Recent headlines for instruments in your watchlists and open holdings.</div>
      <div class="portfolio-toolbar">
        <label>Country<select id="companyNewsCountry" onchange="resetCompanyNewsFiltersAndLoad()"><option value="ALL">All countries</option><option value="US">US</option><option value="IN">India</option><option value="CA">Canada</option></select></label>
        <label>Instrument<select id="companyNewsSymbol" onchange="loadCompanyWatchlistNews()"><option value="">Loading instruments…</option></select></label>
        <label>Sector<select id="companyNewsSector" onchange="loadCompanyWatchlistNews()"><option value="">Loading sectors…</option></select></label>
        <button type="button" class="portfolio-save" onclick="loadCompanyWatchlistNews()">Load News</button>
      </div>
      <div class="portfolio-status" id="companyWatchlistNewsStatus"></div>
      <div id="companyWatchlistNewsFeed"></div>
    </section>
    <div id="marketStatus" class="market-section-spacing">
      <div class="market-overview-loading">Loading market status...</div>
    </div>
    <div id="marketBreadth" class="market-index-card market-section-spacing">
      <div class="market-overview-loading">Loading advances and declines...</div>
    </div>
    <div id="marketVolatility" class="market-index-card market-section-spacing">
      <div class="market-overview-loading">Loading market volatility...</div>
    </div>
    <div id="marketMovers" class="market-index-card market-section-spacing">
      <div class="market-overview-loading">Loading top gainers and losers...</div>
    </div>
    <div id="marketActiveVolume" class="market-index-card market-section-spacing">
      <div class="market-overview-loading">Loading active-volume rankings...</div>
    </div>
    <div id="sectorHeatmap" class="market-index-card market-section-spacing">
      <div class="market-overview-loading">Loading sector heatmap...</div>
    </div>
    <details id="serviceHealthSection" class="service-health-section">
      <summary class="dashboard-strong-label">Service Health</summary>
      <div id="serviceHealthSummary" class="service-health-summary">Loading...</div>
      <div id="serviceHealthWarnings"></div>
      <h4>Schedulers</h4>
      <table><tbody id="serviceHealthSchedulers"></tbody></table>
      <h4>Retry status</h4>
      <table><thead><tr><th>Job</th><th>State</th><th>Attempts</th><th>Last attempt</th><th>Next retry</th><th>Last error</th></tr></thead><tbody id="serviceHealthRetries"></tbody></table>
      <h4>Data freshness</h4>
      <table><thead><tr><th>Type</th><th>Country</th><th>Last updated</th><th>State</th></tr></thead><tbody id="serviceHealthFreshness"></tbody></table>
      <h4>Recent errors</h4>
      <div id="serviceHealthErrors" class="service-health-errors"></div>
    </details>
  </main>
  <script src="/static/dashboard-core.js"></script>
  <script src="/static/dashboard-preferences.js"></script>
  <script src="/static/market-stock.js"></script>
  <script src="/static/instrument-activity.js"></script>
  <script src="/static/stock-chart.js"></script>
  <script src="/static/upcoming-events.js"></script>
  <script src="/static/portfolio.js"></script>
  <script src="/static/instrument-search.js"></script>
  <script src="/static/percentage_alerts.js"></script>
  <script src="/static/volume_alerts.js"></script>
  <script src="/static/breakout_alerts.js"></script>
  <script src="/static/year_high_low_alerts.js"></script>
  <script src="/static/rsi_alerts.js"></script>
  <script src="/static/custom_price_alerts.js"></script>
  <script src="/static/service_health.js"></script>
  <script src="/static/market_stale.js"></script>
  <script src="/static/market_breadth.js"></script>
  <script src="/static/market_volatility.js"></script>
  <script src="/static/market_movers.js"></script>
  <script src="/static/market_volume.js"></script>
  <script src="/static/market_status.js"></script>
  <script src="/static/sector_heatmap.js"></script>
</body>
</html>
'''
