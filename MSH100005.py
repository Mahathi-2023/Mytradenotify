DASHBOARD_TEMPLATE = r'''

<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>My Trade Notify</title>
  <link rel="stylesheet" href="/static/dashboard.css">
</head>
<body>
  <main>
    <h1>My Trade Notify Production Dashboard</h1>
    <div class="header-bar">
      <div>
        <div class="account-name">{{ account_name }}</div>
        <div style="margin-top:6px;font-size:14px;color:#334155">
          <div><strong>Service:</strong> <span id="serviceStatus">Loading...</span></div>
          <div><strong>Started At:</strong> <span id="startedAt">Loading...</span></div>
        </div>
      </div>
      <div class="header-actions">
        <div class="country-row">
          <label for="country" style="font-weight:bold">Country:</label>
          <select id="country" onchange="setCountry(this.value)" style="padding:8px;border-radius:6px">
            {% for country in country_options %}
            <option value="{{ country.code }}"{% if selected_country == country.code or (not selected_country and country.code == 'US') %} selected{% endif %}>{{ country.name }}</option>
            {% endfor %}
          </select>
        </div>
        <div class="header-buttons">
          <button type="button" class="portfolio-toggle" data-help="Manage your watchlist and portfolio." onclick="togglePortfolioPanel(this)">Watchlist &amp; Portfolio</button>
          <button class="feedback-toggle" data-help="Share feedback with admin by email." onclick="toggleFeedbackPanel(this)">Feedback</button>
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
      <div style="font-weight:700; margin-bottom:8px">Share Feedback</div>
      <textarea id="feedbackText" placeholder="Write your feedback here..." oninput="updateFeedbackState()"></textarea>
      <div class="feedback-actions">
        <div class="feedback-meta" id="feedbackMeta">Type your feedback to enable Send.</div>
        <button id="feedbackSend" class="feedback-send" type="button" disabled onclick="sendFeedback(this)">Send</button>
      </div>
    </div>
    <div class="stock-row">
      <label for="stockSymbol" style="font-weight:bold">Stocks:</label>
      <select id="stockSymbol" onchange="onPrimaryStockChange()"></select>
      <div id="stockActiveTooltip" class="chart-hover-tooltip hidden"></div>
      <label for="etfSymbol" style="font-weight:bold">ETFs:</label>
      <select id="etfSymbol" onchange="onEtfChange()"><option value="">Select ETF</option></select>
      <div id="etfActiveTooltip" class="chart-hover-tooltip hidden"></div>
      <div id="bseRow" class="bse-row hidden">
        <label for="bseCategory" style="font-weight:bold">BSE:</label>
        <select id="bseCategory" onchange="onBseCategoryChange()"></select>
      </div>
      <div id="nseRow" class="bse-row hidden">
        <label for="nseCategory" style="font-weight:bold">NSE:</label>
        <select id="nseCategory" onchange="onNseCategoryChange()"></select>
      </div>
      <div id="nasdaqRow" class="bse-row hidden">
        <label for="nasdaqCategory" style="font-weight:bold">NASDAQ:</label>
        <select id="nasdaqCategory" onchange="onUsExchangeCategoryChange('NASDAQ')"></select>
      </div>
      <div id="nyseRow" class="bse-row hidden">
        <label for="nyseCategory" style="font-weight:bold">NYSE:</label>
        <select id="nyseCategory" onchange="onUsExchangeCategoryChange('NYSE')"></select>
      </div>
      <div id="nyseAmericanRow" class="bse-row hidden">
        <label for="nyseAmericanCategory" style="font-weight:bold">NYSE American:</label>
        <select id="nyseAmericanCategory" onchange="onUsExchangeCategoryChange('NYSE American')"></select>
      </div>
      <div id="tsxRow" class="bse-row hidden">
        <label for="tsxCategory" style="font-weight:bold">TSX:</label>
        <select id="tsxCategory" onchange="onCanadaExchangeCategoryChange('TSX')"></select>
      </div>
      <div id="tsxVentureRow" class="bse-row hidden">
        <label for="tsxVentureCategory" style="font-weight:bold">TSX Venture:</label>
        <select id="tsxVentureCategory" onchange="onCanadaExchangeCategoryChange('TSX Venture')"></select>
      </div>
      <div id="cseRow" class="bse-row hidden">
        <label for="cseCategory" style="font-weight:bold">CSE:</label>
        <select id="cseCategory" onchange="onCanadaExchangeCategoryChange('CSE')"></select>
      </div>
    </div>
    <div id="stockDetails" class="stock-details hidden"></div>
    <div id="stockChartBox" class="stock-chart hidden">
      <div class="stock-chart-header">
        <div class="title" id="stockChartTitle">Stock Price Chart</div>
        <div class="stock-chart-controls">
          <label for="chartRange"><strong>Range:</strong></label>
          <select id="chartRange" onchange="loadStockHistory()">
            <option value="1d">1 Day</option>
            <option value="5d">5 Days</option>
            <option value="1mo" selected>1 Month</option>
            <option value="3mo">3 Months</option>
            <option value="6mo">6 Months</option>
            <option value="1y">1 Year</option>
            <option value="2y">2 Years</option>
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
        </div>
      </div>
      <div id="stockChartStatus">Select a stock to view chart data.</div>
      <div class="stock-chart-plot" id="stockChartPlot">
        <svg id="stockChartSvg" viewBox="0 0 760 240" preserveAspectRatio="none"></svg>
        <div id="chartHoverTooltip" class="chart-hover-tooltip hidden"></div>
      </div>
      <div id="stockChartMeta" class="chart-meta"></div>
    </div>
    <div id="companyInfoBox" class="company-info hidden">
      <div class="title" id="companyInfoTitle">Company Info</div>
      <div class="company-grid" id="companyInfoGrid"></div>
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
        </div>
        <div class="portfolio-section hidden" id="alertsSection">
          <div class="portfolio-toolbar">
            <button type="button" class="portfolio-add-transaction" onclick="togglePercentageAlertForm()">Add Percentage Alert</button>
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
      </div>
    </div>
  </main>
  <script src="/static/dashboard-core.js"></script>
  <script src="/static/market-stock.js"></script>
  <script src="/static/stock-chart.js"></script>
  <script src="/static/portfolio.js"></script>
  <script src="/static/instrument-search.js"></script>
  <script src="/static/percentage_alerts.js"></script>
  <script src="/static/volume_alerts.js"></script>
  <script src="/static/breakout_alerts.js"></script>
  <script src="/static/year_high_low_alerts.js"></script>
  <script src="/static/rsi_alerts.js"></script>
  <script src="/static/custom_price_alerts.js"></script>
</body>
</html>
'''
