DASHBOARD_TEMPLATE = r'''

<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>My Trade Notify</title>
  <style>
    body { margin:0; background:#f4f7fb; color:#172033; font-family:Arial,sans-serif; }
    main { max-width:900px; margin:40px auto; padding:20px; }
    h1 { text-align:center; }
    .grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(220px,1fr)); gap:10px; }
    .grid.hidden { display:none; }
    .card {
      background:white;
      border-radius:8px;
      padding:10px 12px;
      box-shadow:0 2px 8px rgba(0,0,0,.06);
      display:flex;
      justify-content:space-between;
      align-items:center;
      gap:10px;
    }
    .label { color:#60708a; font-size:11px; text-transform:uppercase; white-space:nowrap; }
    .value { font-size:13px; font-weight:bold; margin-top:0; white-space:nowrap; text-align:right; }
    .running { color:#16836b; }
    .actions { display:flex; flex-wrap:wrap; gap:12px; justify-content:flex-start; margin:24px 0; }
    .actions-wrap { margin-bottom:10px; }
    button { border:0; border-radius:8px; padding:12px 18px; font-size:15px; font-weight:bold; cursor:pointer; color:white; }
    .daily { background:#2563eb; } .monthly { background:#7c3aed; }
    .alert { background:#dc2626; } .live { background:#ea580c; }
    .feedback-toggle { background:#0f766e; }
    button:disabled { opacity:.6; cursor:wait; }
    .actions button { position:relative; }
    .actions button::before,
    .actions button::after {
      opacity:0;
      pointer-events:none;
      transition:opacity .15s ease, transform .15s ease;
      position:absolute;
      left:50%;
      z-index:20;
    }
    .actions button::before {
      content:'';
      bottom:calc(100% + 4px);
      transform:translateX(-50%) translateY(4px);
      border:6px solid transparent;
      border-top-color:#0f172a;
    }
    .actions button::after {
      content:attr(data-help);
      bottom:calc(100% + 14px);
      transform:translateX(-50%) translateY(4px);
      background:#0f172a;
      color:#fff;
      font-size:12px;
      font-weight:600;
      line-height:1.35;
      border-radius:6px;
      padding:8px 10px;
      min-width:180px;
      max-width:260px;
      text-align:left;
      white-space:normal;
      box-shadow:0 6px 16px rgba(0,0,0,.25);
    }
    .actions button:hover::before,
    .actions button:hover::after,
    .actions button:focus-visible::before,
    .actions button:focus-visible::after {
      opacity:1;
      transform:translateX(-50%) translateY(0);
    }
    #actionResult { max-width:700px; margin:10px auto 0; text-align:center; font-weight:bold; }
    .header-bar { display:flex; align-items:center; justify-content:space-between; margin-bottom:18px; }
    .account-name { font-size:18px; font-weight:bold; }
    .header-actions { display:flex; flex-direction:column; align-items:flex-end; gap:8px; }
    .header-buttons { display:flex; align-items:center; gap:8px; }
    .country-row { display:flex; align-items:center; gap:8px; }
    .stock-row { display:flex; align-items:center; justify-content:flex-start; gap:8px; margin:10px 0 8px; flex-wrap:wrap; }
    .stock-row select { padding:8px; border-radius:6px; width:180px; min-width:140px; max-width:100%; }
    .bse-row { display:flex; align-items:center; gap:8px; }
    .bse-row.hidden { display:none; }
    .stock-timing { margin-left:8px; grid-template-columns:1fr; }
    .stock-timing .card { min-width:280px; }
    .stock-details {
      background:#ffffff;
      border:1px solid #d8e1ef;
      border-radius:8px;
      padding:10px 12px;
      margin:0 auto 10px;
      max-width:760px;
      font-size:14px;
      color:#172033;
    }
    .stock-details.hidden { display:none; }
    .stock-details table { width:100%; border-collapse:collapse; margin-top:8px; font-size:12px; }
    .stock-details th, .stock-details td { border:1px solid #d8e1ef; padding:6px; text-align:left; }
    .stock-details th { background:#f8fbff; }
    .stock-details .title { font-weight:bold; margin-bottom:8px; }
    .stock-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:6px 12px; }
    .stock-item { white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
    .stock-chart {
      background:#ffffff;
      border:1px solid #d8e1ef;
      border-radius:8px;
      padding:12px;
      margin:0 auto 10px;
      max-width:760px;
      color:#172033;
    }
    .stock-chart.hidden { display:none; }
    .stock-chart-header { display:flex; justify-content:space-between; align-items:center; gap:10px; flex-wrap:wrap; }
    .stock-chart-controls { display:flex; align-items:center; gap:8px; flex-wrap:wrap; }
    .stock-chart-controls select { padding:6px 8px; border-radius:6px; }
    #stockChartStatus { font-size:13px; color:#60708a; margin:10px 0; }
    .stock-chart-plot { position:relative; }
    #stockChartSvg { width:100%; height:240px; background:#fbfdff; border:1px solid #e2e8f0; border-radius:6px; }
    .chart-hover-tooltip {
      position:absolute;
      z-index:15;
      pointer-events:none;
      background:#0f172a;
      color:#ffffff;
      font-size:12px;
      border-radius:6px;
      padding:6px 8px;
      white-space:nowrap;
      box-shadow:0 4px 12px rgba(0,0,0,.25);
      transform:translate(10px, -10px);
    }
    .chart-hover-tooltip.hidden { display:none; }
    .chart-meta {
      margin-top:8px;
      padding-top:8px;
      border-top:1px dashed #cbd5e1;
      display:grid;
      grid-template-columns:repeat(auto-fit,minmax(150px,1fr));
      gap:6px 10px;
      font-size:12px;
      color:#475569;
    }
    .chart-meta-item { white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
    .company-info {
      background:#ffffff;
      border:1px solid #d8e1ef;
      border-radius:8px;
      padding:12px;
      margin:0 auto 10px;
      max-width:760px;
      color:#172033;
      font-size:14px;
    }
    .company-info.hidden { display:none; }
    .company-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(220px,1fr)); gap:8px 14px; margin-top:8px; }
    .company-item { white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
    .company-summary { grid-column:1 / -1; line-height:1.45; white-space:normal; }
    .company-section { grid-column:1 / -1; background:#f8fbff; border:1px solid #d8e1ef; border-radius:6px; padding:10px; }
    .company-section-title { font-weight:700; color:#1f3a5f; margin-bottom:6px; }
    .company-list { margin:0; padding-left:18px; line-height:1.45; }
    .company-note { grid-column:1 / -1; font-size:12px; color:#475569; }
    .confidence-badge { margin-left:8px; padding:2px 7px; border-radius:999px; font-size:11px; font-weight:700; text-transform:uppercase; }
    .confidence-high { background:#dcfce7; color:#166534; border:1px solid #86efac; }
    .confidence-medium { background:#fef9c3; color:#854d0e; border:1px solid #fde68a; }
    .confidence-low { background:#fee2e2; color:#991b1b; border:1px solid #fca5a5; }
    .power-button { width:38px; height:38px; padding:0; border-radius:50%; background:#dc2626; color:white; font-size:20px; line-height:38px; text-align:center; }
    .power-button:hover { background:#b91c1c; }
    .power-button { position:relative; }
    .power-button::before,
    .power-button::after {
      opacity:0;
      pointer-events:none;
      transition:opacity .15s ease, transform .15s ease;
      position:absolute;
      left:50%;
      z-index:20;
    }
    .power-button::before {
      content:'';
      bottom:calc(100% + 4px);
      transform:translateX(-50%) translateY(4px);
      border:6px solid transparent;
      border-top-color:#0f172a;
    }
    .power-button::after {
      content:attr(data-help);
      bottom:calc(100% + 14px);
      transform:translateX(-50%) translateY(4px);
      background:#0f172a;
      color:#fff;
      font-size:12px;
      font-weight:600;
      line-height:1.35;
      border-radius:6px;
      padding:8px 10px;
      min-width:70px;
      text-align:center;
      white-space:nowrap;
      box-shadow:0 6px 16px rgba(0,0,0,.25);
    }
    .power-button:hover::before,
    .power-button:hover::after,
    .power-button:focus-visible::before,
    .power-button:focus-visible::after {
      opacity:1;
      transform:translateX(-50%) translateY(0);
    }
    .feedback-box {
      background:#ffffff;
      border:1px solid #d8e1ef;
      border-radius:8px;
      padding:12px;
      max-width:760px;
      margin:0 auto 12px;
    }
    .feedback-box.hidden { display:none; }
    .feedback-box textarea {
      width:100%;
      min-height:120px;
      resize:vertical;
      border:1px solid #cbd5e1;
      border-radius:8px;
      padding:10px;
      box-sizing:border-box;
      font-family:Arial,sans-serif;
      font-size:14px;
      color:#172033;
    }
    .feedback-actions {
      margin-top:10px;
      display:flex;
      align-items:center;
      justify-content:space-between;
      gap:12px;
      flex-wrap:wrap;
    }
    .feedback-meta { font-size:12px; color:#60708a; }
    .feedback-send { background:#0284c7; }
    .stock-change-positive { color:#16836b; font-weight:700; }
    .stock-change-negative { color:#dc2626; font-weight:700; }
    .stock-change-neutral { color:#60708a; font-weight:700; }
    .portfolio-toggle { background:#475569; }
    .portfolio-panel { background:white; border:1px solid #d8e1ef; border-radius:10px; padding:14px; margin:10px 0 14px; box-shadow:0 4px 14px rgba(15,23,42,.07); }
    .portfolio-panel.hidden { display:none; }
    .portfolio-tabs { display:flex; gap:8px; margin-bottom:12px; flex-wrap:wrap; }
    .portfolio-tab { background:#e2e8f0; color:#334155; padding:8px 12px; }
    .portfolio-tab.active { background:#2563eb; color:white; }
    .portfolio-summary { display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:8px; margin-bottom:12px; }
    .portfolio-summary-card { background:#f8fafc; border:1px solid #e2e8f0; border-radius:8px; padding:10px; }
    .portfolio-summary-card strong { display:block; margin-top:4px; }
    .portfolio-table-wrap { overflow:auto; }
    .portfolio-table { width:100%; border-collapse:collapse; font-size:12px; margin-bottom:12px; }
    .portfolio-table th,.portfolio-table td { border:1px solid #dbe4ef; padding:7px; text-align:left; white-space:nowrap; }
    .portfolio-table th { background:#f1f5f9; }
    .portfolio-form { display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:8px; align-items:end; margin:8px 0 12px; }
    .portfolio-form label { display:flex; flex-direction:column; gap:4px; font-size:12px; font-weight:bold; }
    .portfolio-form input,.portfolio-form select { box-sizing:border-box; width:100%; padding:8px; border:1px solid #cbd5e1; border-radius:6px; }
    .portfolio-save { background:#16836b; }
    .portfolio-remove { background:#dc2626; padding:6px 8px; font-size:12px; }
    .portfolio-section.hidden { display:none; }
    .portfolio-toolbar { display:flex; gap:8px; align-items:center; flex-wrap:wrap; margin:8px 0 12px; }
    .portfolio-toolbar button { padding:8px 10px; font-size:12px; }
    .portfolio-add-watchlist { background:#2563eb; }
    .portfolio-add-transaction { background:#16836b; }
    .portfolio-status { min-height:18px; margin:8px 0; font-size:12px; color:#475569; }
    .portfolio-empty { padding:16px; text-align:center; color:#64748b; background:#f8fafc; border-radius:8px; }
    .portfolio-positive { color:#16836b; font-weight:700; }
    .portfolio-negative { color:#dc2626; font-weight:700; }
    .portfolio-search-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(260px,1fr)); gap:12px; margin:8px 0 12px; }
    .portfolio-search-box { position:relative; background:#f8fafc; border:1px solid #dbe4ef; border-radius:8px; padding:10px; }
    .portfolio-search-box label { display:block; font-size:12px; font-weight:bold; margin-bottom:6px; }
    .portfolio-search-box input { box-sizing:border-box; width:100%; padding:9px 10px; border:1px solid #cbd5e1; border-radius:6px; }
    .portfolio-search-results { display:flex; flex-direction:column; gap:6px; max-height:220px; overflow:auto; margin-top:8px; }
    .portfolio-search-result { display:flex; align-items:center; justify-content:space-between; gap:8px; background:white; border:1px solid #e2e8f0; border-radius:6px; padding:7px 8px; }
    .portfolio-search-result-main { min-width:0; }
    .portfolio-search-result-name { font-size:12px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
    .portfolio-search-result-symbol { font-size:11px; color:#64748b; }
    .portfolio-search-add { background:#2563eb; padding:7px 9px; font-size:11px; flex:none; }
  </style>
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
      </div>
    </div>
  </main>
  <script>
    let resultClearTimer = null;
    let loadedStocksCountry = null;
    let stockLoadSequence = 0;
    let activeTimingLabel = null;
    let chartState = null;
    let activeCategoryExchange = null;
    const categoryTableState = {
      bse: {category: '', rows: [], sortKey: null, sortDirection: 'asc'},
      nse: {category: '', rows: [], sortKey: null, sortDirection: 'asc'},
      canada: {category: '', exchange: '', rows: [], sortKey: null, sortDirection: 'asc'}
    };

    const indiaCategoryTableState = {
      bse: {rows: [], sortKey: '', sortDirection: 'asc'},
      nse: {rows: [], sortKey: '', sortDirection: 'asc'}
    };

    function scheduleResultClear(delayMs = 5000) {
      const result = document.getElementById('actionResult');
      if (resultClearTimer) {
        clearTimeout(resultClearTimer);
      }
      resultClearTimer = setTimeout(() => {
        if (result && result.dataset.notice !== '1') {
          result.textContent = '';
        }
      }, delayMs);
    }

    function formatTimeOnly(value, fallback='Not yet generated') {
      if (!value) {
        return fallback;
      }

      const text = String(value);
      if (text.toLowerCase().includes('not yet')) {
        return text;
      }

      const timePart = text.includes('T') ? text.split('T')[1] : (text.split(' ')[1] || '');
      const pieces = timePart.split(':');
      if (pieces.length < 2) {
        return text;
      }

      const hour24 = Number(pieces[0]);
      const minute = pieces[1];
      if (Number.isNaN(hour24)) {
        return text;
      }

      const suffix = hour24 >= 12 ? 'PM' : 'AM';
      const hour12 = hour24 % 12 || 12;
      return `${String(hour12).padStart(2, '0')}:${minute} ${suffix}`;
    }

    function formatDateTime12(value, fallback='Not available') {
      if (!value) {
        return fallback;
      }

      const text = String(value);
      const parts = text.includes('T') ? text.split('T') : text.split(' ');
      if (parts.length < 2) {
        return text;
      }

      const datePart = parts[0];
      const timePart = parts[1];
      const pieces = timePart.split(':');
      if (pieces.length < 2) {
        return `${datePart} ${timePart}`;
      }

      const hour24 = Number(pieces[0]);
      const minute = pieces[1];
      const second = pieces[2] || '00';
      if (Number.isNaN(hour24)) {
        return `${datePart} ${timePart}`;
      }

      const suffix = hour24 >= 12 ? 'PM' : 'AM';
      const hour12 = hour24 % 12 || 12;
      return `${datePart} ${String(hour12).padStart(2, '0')}:${minute}:${second} ${suffix}`;
    }

    function formatNumber(value, digits = 2) {
      if (value === null || value === undefined || value === '') {
        return '-';
      }
      const num = Number(value);
      if (Number.isNaN(num)) {
        return '-';
      }
      return num.toLocaleString(undefined, {
        minimumFractionDigits: digits,
        maximumFractionDigits: digits,
      });
    }

    function formatCompactNumber(value) {
      if (value === null || value === undefined || value === '') {
        return '-';
      }
      const num = Number(value);
      if (Number.isNaN(num)) {
        return '-';
      }
      return num.toLocaleString(undefined, {
        notation: 'compact',
        maximumFractionDigits: 2,
      });
    }

    function formatPercentFromDecimal(value) {
      if (value === null || value === undefined || value === '') {
        return '-';
      }
      const num = Number(value);
      if (Number.isNaN(num)) {
        return '-';
      }
      return `${(num * 100).toFixed(2)}%`;
    }

    function toText(value, fallback = '-') {
      if (value === null || value === undefined) {
        return fallback;
      }
      const text = String(value).trim();
      return text ? text : fallback;
    }

    function escapeHtml(value) {
      return String(value)
        .replaceAll('&', '&amp;')
        .replaceAll('<', '&lt;')
        .replaceAll('>', '&gt;')
        .replaceAll('"', '&quot;')
        .replaceAll("'", '&#39;');
    }

    function asList(value) {
      if (Array.isArray(value)) {
        return value.map((item) => String(item || '').trim()).filter(Boolean);
      }
      const text = String(value || '').trim();
      return text ? [text] : [];
    }

    function normalizeConfidence(confidence) {
      const value = String(confidence || '').trim().toLowerCase();
      if (value === 'high' || value === 'medium' || value === 'low') {
        return value;
      }
      return 'low';
    }

    function renderConfidenceBadge(confidence, hint) {
      const level = normalizeConfidence(confidence);
      const title = escapeHtml(toText(hint, `Confidence: ${level}`));
      return `<span class="confidence-badge confidence-${level}" title="${title}">${escapeHtml(level)}</span>`;
    }

    function renderListSection(title, items, emptyText, confidence, confidenceHint) {
      const safeTitle = escapeHtml(title);
      const listItems = asList(items);
      const badge = renderConfidenceBadge(confidence, confidenceHint);
      if (listItems.length === 0) {
        return `<div class="company-section"><div class="company-section-title">${safeTitle}${badge}</div><div>${escapeHtml(emptyText)}</div></div>`;
      }
      const htmlItems = listItems.map((item) => `<li>${escapeHtml(item)}</li>`).join('');
      return `<div class="company-section"><div class="company-section-title">${safeTitle}${badge}</div><ul class="company-list">${htmlItems}</ul></div>`;
    }

    function setStockDetailsMessage(message) {
      const target = document.getElementById('stockDetails');
      target.classList.remove('hidden');
      target.innerHTML = message;
    }

    function hideStockDetails() {
      const target = document.getElementById('stockDetails');
      target.classList.add('hidden');
      target.innerHTML = '';
    }

    function hideStockChart() {
      const chartBox = document.getElementById('stockChartBox');
      const chartStatus = document.getElementById('stockChartStatus');
      const chartSvg = document.getElementById('stockChartSvg');
      const chartTitle = document.getElementById('stockChartTitle');
      const chartMeta = document.getElementById('stockChartMeta');
      const hoverTooltip = document.getElementById('chartHoverTooltip');
      chartBox.classList.add('hidden');
      chartStatus.textContent = 'Select a stock to view chart data.';
      chartTitle.textContent = 'Stock Price Chart';
      chartSvg.innerHTML = '';
      chartMeta.innerHTML = '';
      hoverTooltip.classList.add('hidden');
      hoverTooltip.textContent = '';
      chartState = null;
    }

    function hideCompanyInfo() {
      const box = document.getElementById('companyInfoBox');
      const grid = document.getElementById('companyInfoGrid');
      box.classList.add('hidden');
      grid.innerHTML = '';
    }

    function setCompanyInfo(data) {
      const box = document.getElementById('companyInfoBox');
      const title = document.getElementById('companyInfoTitle');
      const grid = document.getElementById('companyInfoGrid');
      title.textContent = `${data.symbol} ${isEtfSelection() ? 'ETF Info' : 'Company Info'}`;

      const locationParts = [toText(data.city, ''), toText(data.state, ''), toText(data.country, '')].filter(Boolean);
      const location = locationParts.length ? locationParts.join(', ') : '-';
      const website = toText(data.website);
      const modelBadge = renderConfidenceBadge(data.business_model_confidence, data.business_model_confidence_reason);

      const fields = [
        [isEtfSelection() ? 'ETF Name' : 'Stock/Company Name', toText(data.company_name)],
        ['Business Model', `${toText(data.business_model)} ${modelBadge}`],
        ['CEO', toText(data.ceo)],
        ['Sector', toText(data.sector)],
        ['Industry', toText(data.industry)],
        ['Location', location],
        ['Exchange', toText(data.exchange)],
        ['Currency', toText(data.currency)],
        ['Employees', formatCompactNumber(data.employees)],
        ['Market Cap', formatCompactNumber(data.market_cap)],
        ['Enterprise Value', formatCompactNumber(data.enterprise_value)],
        ['Beta', formatNumber(data.beta, 2)],
        ['Trailing P/E', formatNumber(data.trailing_pe, 2)],
        ['Forward P/E', formatNumber(data.forward_pe, 2)],
        ['Dividend Yield', formatPercentFromDecimal(data.dividend_yield)],
        ['52W Low', formatNumber(data.fifty_two_week_low, 2)],
        ['52W High', formatNumber(data.fifty_two_week_high, 2)],
        ['Previous Close', formatNumber(data.previous_close, 2)],
        ['Open', formatNumber(data.open_price, 2)],
        ['Volume', formatCompactNumber(data.volume)],
        ['Avg Volume', formatCompactNumber(data.average_volume)],
        ['Website', website === '-' ? '-' : `<a href="${escapeHtml(website)}" target="_blank" rel="noopener noreferrer">${escapeHtml(website)}</a>`],
      ];

      const changeClass = (value) => {
        const numeric = Number(value);
        return !Number.isFinite(numeric) || numeric === 0 ? 'stock-change-neutral' : numeric > 0 ? 'stock-change-positive' : 'stock-change-negative';
      };

      const itemsHtml = fields.map(([label, value]) => {
        const isChangeField = label === 'Change' || label === 'Change %';
        const displayValue = value == null || value === '' ? '-' : value;
        const changeClassName = isChangeField ? changeClass(label === 'Change %' ? Number(String(displayValue).replace('%', '')) : details.change) : '';
        return `<div class="company-item"><strong>${escapeHtml(label)}:</strong> <span class="${changeClassName}">${escapeHtml(displayValue)}</span></div>`;
      }).join('');

      const summary = toText(data.business_summary, 'Business summary not available.');
      const summaryHtml = `<div class="company-summary"><strong>Business Summary:</strong> ${escapeHtml(summary)}</div>`;

      const serviceOffersHtml = renderListSection(
        'Service Offerings',
        data.service_offerings,
        'Service offerings are not explicitly listed in the available public summary.',
        data.service_offerings_confidence,
        data.service_offerings_confidence_reason
      );
      const serviceCustomersHtml = renderListSection(
        'Service Customers / Organizations',
        data.service_customer_segments,
        'Specific service customer organizations are not clearly named in the available data.',
        data.service_customer_segments_confidence,
        data.service_customer_segments_confidence_reason
      );
      const productOffersHtml = renderListSection(
        'Products / Solutions',
        data.product_offerings,
        'Products are not explicitly listed in the available public summary.',
        data.product_offerings_confidence,
        data.product_offerings_confidence_reason
      );
      const productCustomersHtml = renderListSection(
        'Product Users / Customer Segments',
        data.product_customer_segments,
        'Specific product user companies are not clearly named in the available data.',
        data.product_customer_segments_confidence,
        data.product_customer_segments_confidence_reason
      );
      const disclosureHtml = `<div class="company-note"><strong>Note:</strong> ${escapeHtml(toText(data.customer_disclosure_note, 'Customer lists depend on what is publicly disclosed by the company.'))}</div>`;

      grid.innerHTML = itemsHtml + summaryHtml + serviceOffersHtml + serviceCustomersHtml + productOffersHtml + productCustomersHtml + disclosureHtml;
      box.classList.remove('hidden');
    }

    async function loadCompanyInfo(symbol) {
      if (!symbol) {
        hideCompanyInfo();
        return;
      }
      try {
        const response = await fetch(`/api/stock-company-info?symbol=${encodeURIComponent(symbol)}`, {
          headers: {'Accept': 'application/json'},
          redirect: 'follow'
        });
        if (response.redirected || response.status === 302) {
          window.location.href = '/login';
          return;
        }
        const data = await response.json();
        if (!response.ok || !data.success) {
          hideCompanyInfo();
          return;
        }
        setCompanyInfo(data);
      } catch (error) {
        hideCompanyInfo();
      }
    }

    function shortTimeLabel(value) {
      if (!value) {
        return '-';
      }
      const text = String(value);
      return text.length > 16 ? text.slice(0, 16) : text;
    }

    function renderStockChart(points) {
      const chartSvg = document.getElementById('stockChartSvg');
      const chartMeta = document.getElementById('stockChartMeta');
      if (!Array.isArray(points) || points.length < 2) {
        chartSvg.innerHTML = '';
        chartMeta.innerHTML = '';
        chartState = null;
        return;
      }

      const values = points.map((p) => Number(p.c)).filter((v) => !Number.isNaN(v));
      if (values.length < 2) {
        chartSvg.innerHTML = '';
        return;
      }

      const width = 760;
      const height = 240;
      const padLeft = 36;
      const padRight = 12;
      const padTop = 14;
      const padBottom = 24;
      const minY = Math.min(...values);
      const maxY = Math.max(...values);
      const spanY = maxY - minY || 1;
      const innerW = width - padLeft - padRight;
      const innerH = height - padTop - padBottom;

      const chartPoints = points.map((p, index) => {
        const x = padLeft + (index / (points.length - 1)) * innerW;
        const yValue = Number(p.c);
        const y = padTop + ((maxY - yValue) / spanY) * innerH;
        return {
          x,
          y,
          t: String(p.t || ''),
          o: Number(p.o),
          h: Number(p.h),
          l: Number(p.l),
          c: yValue,
        };
      });

      const polyPoints = chartPoints.map((p) => `${p.x.toFixed(2)},${p.y.toFixed(2)}`).join(' ');

      const lastValue = values[values.length - 1];
      const firstValue = values[0];
      const up = lastValue >= firstValue;
      const lineColor = up ? '#16836b' : '#dc2626';
      const firstTime = shortTimeLabel(chartPoints[0].t);
      const lastTime = shortTimeLabel(chartPoints[chartPoints.length - 1].t);
      const rangeText = document.getElementById('chartRange').value;
      const intervalText = document.getElementById('chartInterval').value;
      const midY = minY + spanY / 2;

      chartSvg.innerHTML =
        `<line x1="${padLeft}" y1="${padTop}" x2="${padLeft}" y2="${height - padBottom}" stroke="#cbd5e1" />` +
        `<line x1="${padLeft}" y1="${height - padBottom}" x2="${width - padRight}" y2="${height - padBottom}" stroke="#cbd5e1" />` +
        `<polyline fill="none" stroke="${lineColor}" stroke-width="2.2" points="${polyPoints}" />` +
        `<text x="4" y="${padTop + 4}" font-size="11" fill="#475569">${formatNumber(maxY)}</text>` +
        `<text x="4" y="${(padTop + innerH / 2 + 4).toFixed(2)}" font-size="11" fill="#64748b">${formatNumber(midY)}</text>` +
        `<text x="4" y="${height - padBottom}" font-size="11" fill="#475569">${formatNumber(minY)}</text>` +
        `<text x="${padLeft}" y="${height - 6}" font-size="11" fill="#475569">${firstTime}</text>` +
        `<text x="${width - padRight}" y="${height - 6}" text-anchor="end" font-size="11" fill="#475569">${lastTime}</text>` +
        `<text x="${width - 155}" y="12" font-size="11" fill="${lineColor}">Last: ${formatNumber(lastValue)}</text>` +
        `<text x="${width - 250}" y="26" font-size="11" fill="#475569">Range: ${rangeText} | Interval: ${intervalText}</text>` +
        `<line id="chartHoverLine" x1="0" y1="0" x2="0" y2="0" stroke="#334155" stroke-width="1" stroke-dasharray="4 3" style="display:none" />` +
        `<circle id="chartHoverDot" cx="0" cy="0" r="4" fill="${lineColor}" stroke="#ffffff" stroke-width="1.5" style="display:none" />`;

      chartState = {
        width,
        height,
        padTop,
        padBottom,
        points: chartPoints,
      };

      chartMeta.innerHTML =
        `<div class="chart-meta-item"><strong>Range:</strong> ${rangeText}</div>` +
        `<div class="chart-meta-item"><strong>Interval:</strong> ${intervalText}</div>` +
        `<div class="chart-meta-item"><strong>Value Range:</strong> ${formatNumber(minY)} to ${formatNumber(maxY)}</div>` +
        `<div class="chart-meta-item"><strong>Start:</strong> ${firstTime}</div>` +
        `<div class="chart-meta-item"><strong>End:</strong> ${lastTime}</div>` +
        `<div class="chart-meta-item"><strong>Points:</strong> ${chartPoints.length}</div>`;
    }

    function bindChartHover() {
      const plot = document.getElementById('stockChartPlot');
      const svg = document.getElementById('stockChartSvg');
      const tooltip = document.getElementById('chartHoverTooltip');

      const hideHover = () => {
        const hoverLine = document.getElementById('chartHoverLine');
        const hoverDot = document.getElementById('chartHoverDot');
        if (hoverLine) {
          hoverLine.style.display = 'none';
        }
        if (hoverDot) {
          hoverDot.style.display = 'none';
        }
        tooltip.classList.add('hidden');
      };

      const showHover = (clientX) => {
        if (!chartState || !chartState.points || chartState.points.length < 2) {
          hideHover();
          return;
        }

        const rect = svg.getBoundingClientRect();
        if (!rect.width) {
          hideHover();
          return;
        }

        const xPx = Math.max(0, Math.min(rect.width, clientX - rect.left));
        const ratio = xPx / rect.width;
        const maxIndex = chartState.points.length - 1;
        const idx = Math.max(0, Math.min(maxIndex, Math.round(ratio * maxIndex)));
        const point = chartState.points[idx];

        const hoverLine = document.getElementById('chartHoverLine');
        const hoverDot = document.getElementById('chartHoverDot');
        if (hoverLine && hoverDot) {
          hoverLine.style.display = 'block';
          hoverLine.setAttribute('x1', point.x.toFixed(2));
          hoverLine.setAttribute('x2', point.x.toFixed(2));
          hoverLine.setAttribute('y1', String(chartState.padTop));
          hoverLine.setAttribute('y2', String(chartState.height - chartState.padBottom));

          hoverDot.style.display = 'block';
          hoverDot.setAttribute('cx', point.x.toFixed(2));
          hoverDot.setAttribute('cy', point.y.toFixed(2));
        }

        const yPx = (point.y / chartState.height) * rect.height;
        tooltip.textContent = `${shortTimeLabel(point.t)} | O:${formatNumber(point.o)} H:${formatNumber(point.h)} L:${formatNumber(point.l)} C:${formatNumber(point.c)}`;
        tooltip.style.left = `${xPx + 10}px`;
        tooltip.style.top = `${Math.max(8, yPx - 24)}px`;
        tooltip.classList.remove('hidden');
      };

      plot.addEventListener('mousemove', (event) => showHover(event.clientX));
      plot.addEventListener('mouseleave', hideHover);
      plot.addEventListener('touchmove', (event) => {
        if (event.touches && event.touches[0]) {
          showHover(event.touches[0].clientX);
        }
      }, {passive: true});
      plot.addEventListener('touchend', hideHover);
    }

    function getSelectedSymbol() {
      const etfSelect = document.getElementById('etfSymbol');
      if (etfSelect && etfSelect.value) return etfSelect.value;
      return document.getElementById('stockSymbol').value;
    }

    function onPrimaryStockChange() {
      const etfSelect = document.getElementById('etfSymbol');
      if (etfSelect) etfSelect.value = '';

      const categorySelect = document.getElementById('bseCategory');
      const nseCategorySelect = document.getElementById('nseCategory');
      const nasdaqCategorySelect = document.getElementById('nasdaqCategory');
      const nyseCategorySelect = document.getElementById('nyseCategory');
      const nyseAmericanCategorySelect = document.getElementById('nyseAmericanCategory');
      const tsxCategorySelect = document.getElementById('tsxCategory');
      const tsxVentureCategorySelect = document.getElementById('tsxVentureCategory');
      const cseCategorySelect = document.getElementById('cseCategory');
      if (categorySelect) {
        categorySelect.value = '';
      }
      if (nseCategorySelect) {
        nseCategorySelect.value = '';
      }
      if (nasdaqCategorySelect) {
        nasdaqCategorySelect.value = '';
      }
      if (nyseCategorySelect) {
        nyseCategorySelect.value = '';
      }
      if (nyseAmericanCategorySelect) {
        nyseAmericanCategorySelect.value = '';
      }
      if (tsxCategorySelect) {
        tsxCategorySelect.value = '';
      }
      if (tsxVentureCategorySelect) {
        tsxVentureCategorySelect.value = '';
      }
      if (cseCategorySelect) {
        cseCategorySelect.value = '';
      }
      loadSelectedStock();
    }

    function onEtfChange() {
      const etfSelect = document.getElementById('etfSymbol');
      const primarySelect = document.getElementById('stockSymbol');
      if (primarySelect) primarySelect.value = '';

      const categoryIds = ['bseCategory','nseCategory','nasdaqCategory','nyseCategory','nyseAmericanCategory','tsxCategory','tsxVentureCategory','cseCategory'];
      categoryIds.forEach((id) => { const select = document.getElementById(id); if (select) select.value = ''; });

      if (!etfSelect || !etfSelect.value) {
        hideStockDetails(); hideStockChart(); hideCompanyInfo();
        return;
      }
      loadSelectedStock();
    }

    function onBseCategoryChange() {
      clearEtfSelection();

      const categorySelect = document.getElementById('bseCategory');
      const category = categorySelect ? categorySelect.value : '';

      const nseCategorySelect = document.getElementById('nseCategory');
      if (nseCategorySelect) nseCategorySelect.value = '';

      const nasdaqCategorySelect = document.getElementById('nasdaqCategory');
      if (nasdaqCategorySelect) nasdaqCategorySelect.value = '';

      const nyseCategorySelect = document.getElementById('nyseCategory');
      if (nyseCategorySelect) nyseCategorySelect.value = '';

      const nyseAmericanCategorySelect = document.getElementById('nyseAmericanCategory');
      if (nyseAmericanCategorySelect) nyseAmericanCategorySelect.value = '';

      const tsxCategorySelect = document.getElementById('tsxCategory');
      if (tsxCategorySelect) tsxCategorySelect.value = '';

      const tsxVentureCategorySelect = document.getElementById('tsxVentureCategory');
      if (tsxVentureCategorySelect) tsxCategorySelect.value = '';

      const cseCategorySelect = document.getElementById('cseCategory');
      if (cseCategorySelect) cseCategorySelect.value = '';

      const primarySelect = document.getElementById('stockSymbol');
      if (primarySelect) {
        primarySelect.value = '';
      }
      if (!category) {
        hideStockDetails();
        hideStockChart();
        hideCompanyInfo();
        return;
      }
      activeCategoryExchange = 'bse';
      loadBseCategoryDetails(category, false);
    }

    function onNseCategoryChange() {
      clearEtfSelection();

      const categorySelect = document.getElementById('nseCategory');
      const category = categorySelect ? categorySelect.value : '';

      const primarySelect = document.getElementById('stockSymbol');
      if (primarySelect) primarySelect.value = '';

      const bseSelect = document.getElementById('bseCategory');
      if (bseSelect) bseSelect.value = '';

      const nasdaqCategorySelect = document.getElementById('nasdaqCategory');
      if (nasdaqCategorySelect) nasdaqCategorySelect.value = '';

      const nyseCategorySelect = document.getElementById('nyseCategory');
      if (nyseCategorySelect) nyseCategorySelect.value = '';

      const nyseAmericanCategorySelect = document.getElementById('nyseAmericanCategory');
      if (nyseAmericanCategorySelect) nyseAmericanCategorySelect.value = '';

      const tsxCategorySelect = document.getElementById('tsxCategory');
      if (tsxCategorySelect) tsxCategorySelect.value = '';

      const tsxVentureCategorySelect = document.getElementById('tsxVentureCategory');
      if (tsxCategorySelect) tsxCategorySelect.value = '';

      const cseCategorySelect = document.getElementById('cseCategory');
      if (cseCategorySelect) cseCategorySelect.value = '';

      if (!category) {
        hideStockDetails(); hideStockChart(); hideCompanyInfo(); return;
      }
      activeCategoryExchange = 'nse';
      loadNseCategoryDetails(category, false);
    }

    async function onUsExchangeCategoryChange(exchange) {
      clearEtfSelection();

      const primarySelect = document.getElementById('stockSymbol');
      const bseSelect = document.getElementById('bseCategory');
      const nseSelect = document.getElementById('nseCategory');
      if (bseSelect) bseSelect.value = '';
      if (nseSelect) nseSelect.value = '';

      const nasdaqCategorySelect = document.getElementById('nasdaqCategory');
      const nyseCategorySelect = document.getElementById('nyseCategory');
      const nyseAmericanCategorySelect = document.getElementById('nyseAmericanCategory');

      let category = '';
      if (exchange === 'NASDAQ') {
        category = nasdaqCategorySelect ? nasdaqCategorySelect.value : '';
        if (nyseCategorySelect) nyseCategorySelect.value = '';
        if (nyseAmericanCategorySelect) nyseAmericanCategorySelect.value = '';
      } else if (exchange === 'NYSE') {
        category = nyseCategorySelect ? nyseCategorySelect.value : '';
        if (nasdaqCategorySelect) nasdaqCategorySelect.value = '';
        if (nyseAmericanCategorySelect) nyseAmericanCategorySelect.value = '';
      } else if (exchange === 'NYSE American') {
        category = nyseAmericanCategorySelect ? nyseAmericanCategorySelect.value : '';
        if (nasdaqCategorySelect) nasdaqCategorySelect.value = '';
        if (nyseCategorySelect) nyseCategorySelect.value = '';
      }

      if (!category) {
        hideStockDetails(); hideStockChart(); hideCompanyInfo();
        if (typeof loadStocks === 'function') loadStocks('US');
        return;
      }

      if (primarySelect) primarySelect.innerHTML = '<option value="">Loading exchange category...</option>';
      hideStockDetails(); hideStockChart(); hideCompanyInfo();

      try {
        const response = await fetch(`/api/us-exchange-category?exchange=${encodeURIComponent(exchange)}&category=${encodeURIComponent(category)}`, {redirect:'follow'});
        const data = await response.json();
        if (!response.ok || !data.success || !Array.isArray(data.records)) {
          if (primarySelect) primarySelect.innerHTML = '<option value="">Unable to load stocks</option>';
          setStockDetailsMessage(data.message || `Unable to load ${exchange} ${category} stocks.`);
          return;
        }

        const records = data.records.slice().sort((a,b) => String(a.name || a.symbol).localeCompare(String(b.name || b.symbol), undefined, {numeric:true,sensitivity:'base'}));
        if (primarySelect) {
          primarySelect.innerHTML = '<option value="">Select Stock</option>' + records.map((item) =>
            `<option value="${escapeHtml(item.symbol)}">${escapeHtml(item.name || item.symbol)} (${escapeHtml(item.symbol)})</option>`
          ).join('');
        }

        const tableRows = records.map((item) => {
          const hasChange = item.change_percent !== null && item.change_percent !== undefined && !Number.isNaN(Number(item.change_percent));
          const changeText = hasChange ? `${Number(item.change_percent) >= 0 ? '+' : ''}${formatNumber(item.change_percent)}%` : '-';
          const changeColor = hasChange && Number(item.change_percent) >= 0 ? '#16836b' : '#dc2626';
          const volumeText = item.volume === null || item.volume === undefined ? '-' : Number(item.volume).toLocaleString();
          return `<tr><td>${escapeHtml(item.name || item.symbol)}</td><td>${formatNumber(item.open_price)}</td><td>${formatNumber(item.close_price)}</td><td>${formatNumber(item.high_price)}</td><td>${formatNumber(item.low_price)}</td><td>${volumeText}</td><td style="color:${changeColor}">${changeText}</td></tr>`;
        }).join('');
        const headers = [
          ['Name', 'name'], ['Open', 'open'], ['Close', 'close'], ['High', 'high'],
          ['Low', 'low'], ['Volume', 'volume'], ['Change %', 'change']
        ];
        const headerHtml = headers.map(([label, key]) =>
          `<th><button type="button" title="Sort by ${label}" style="border:0;background:transparent;color:inherit;font-weight:700;padding:4px;cursor:pointer;white-space:nowrap">${label} ↕</button></th>`
        ).join('');
        const unavailableRows = records.filter((item) =>
          item.open_price === null && item.close_price === null && item.high_price === null && item.low_price === null && item.volume === null
        );
        const unavailableNote = unavailableRows.length
          ? `<div style="margin-top:10px;color:#7c2d12;font-size:12px"><strong>Note:</strong> Data is unavailable for ${unavailableRows.map((item) => escapeHtml(item.name || item.symbol)).join(', ')}. This may be due to a newly listed, suspended, delisted, or incorrectly mapped ticker, or an unavailable live quote.</div>`
          : '';
        setStockDetailsMessage(
          `<div class="title">${escapeHtml(exchange)} Category: ${escapeHtml(category)} (${records.length} stocks) <button type="button" title="Refresh live market details" aria-label="Refresh ${escapeHtml(exchange)} category" onclick="onUsExchangeCategoryRefresh('${escapeHtml(exchange)}','${escapeHtml(category)}')" style="display:inline-flex;align-items:center;justify-content:center;width:28px;height:28px;cursor:pointer;border:1px solid #2563eb;background:#eff6ff;color:#2563eb;border-radius:50%;font-size:18px;line-height:1;flex:none">↻</button></div>` +
          `<table><thead><tr>${headerHtml}</tr></thead><tbody>${tableRows}</tbody></table>` +
          unavailableNote
        );
      } catch (error) {
        if (primarySelect) primarySelect.innerHTML = '<option value="">Unable to load stocks</option>';
      }
    }

    async function onUsExchangeCategoryRefresh(exchange, category) {
      setStockDetailsMessage('Refreshing live market details...');
      try {
        const response = await fetch(`/api/us-exchange-category?exchange=${encodeURIComponent(exchange)}&category=${encodeURIComponent(category)}&refresh=true`, {redirect:'follow'});
        const data = await response.json();
        if (!response.ok || !data.success || !Array.isArray(data.records)) {
          setStockDetailsMessage(data.message || `Unable to refresh ${exchange} ${category} stocks.`);
          return;
        }
        const records = data.records;
        const tableRows = records.map((item) => {
          const hasChange = item.change_percent !== null && item.change_percent !== undefined && !Number.isNaN(Number(item.change_percent));
          const changeText = hasChange ? `${Number(item.change_percent) >= 0 ? '+' : ''}${formatNumber(item.change_percent)}%` : '-';
          const changeColor = hasChange && Number(item.change_percent) >= 0 ? '#16836b' : '#dc2626';
          const volumeText = item.volume === null || item.volume === undefined ? '-' : Number(item.volume).toLocaleString();
          return `<tr><td>${escapeHtml(item.name || item.symbol)}</td><td>${formatNumber(item.open_price)}</td><td>${formatNumber(item.close_price)}</td><td>${formatNumber(item.high_price)}</td><td>${formatNumber(item.low_price)}</td><td>${volumeText}</td><td style="color:${changeColor}">${changeText}</td></tr>`;
        }).join('');
        const headerHtml = ['Name','Open','Close','High','Low','Volume','Change %'].map((label) => `<th><button type="button" style="border:0;background:transparent;color:inherit;font-weight:700;padding:4px;cursor:pointer;white-space:nowrap">${label} ↕</button></th>`).join('');
        setStockDetailsMessage(
          `<div class="title" style="display:flex;align-items:center;gap:8px">${escapeHtml(exchange)} Category: ${escapeHtml(category)} (${records.length} stocks) <button type="button" title="Refresh live market details" aria-label="Refresh ${escapeHtml(exchange)} category" onclick="onUsExchangeCategoryRefresh('${escapeHtml(exchange)}','${escapeHtml(category)}')" style="display:inline-flex;align-items:center;justify-content:center;width:28px;height:28px;cursor:pointer;border:1px solid #2563eb;background:#eff6ff;color:#2563eb;border-radius:50%;font-size:18px;line-height:1;flex:none">↻</button></div>` +
          `<table><thead><tr>${headerHtml}</tr></thead><tbody>${tableRows}</tbody></table>`
        );
      } catch (error) {
        setStockDetailsMessage(`Unable to refresh ${escapeHtml(exchange)} ${escapeHtml(category)} stocks right now.`);
      }
    }

    async function loadIndiaCategoryDetails(exchange, category, forceRefresh = false) {
      const primarySelect = document.getElementById('stockSymbol');
      hideStockDetails(); hideStockChart(); hideCompanyInfo();
      if (primarySelect) primarySelect.innerHTML = '<option value="">Loading category stocks...</option>';

      const endpoint = exchange === 'BSE' ? '/api/bse-category-details' : '/api/nse-category-details';
      try {
        const response = await fetch(`${endpoint}?category=${encodeURIComponent(category)}${forceRefresh ? '&refresh=true' : ''}`, {redirect:'follow'});
        const data = await response.json();
        if (!response.ok || !data.success || !Array.isArray(data.rows)) {
          if (primarySelect) primarySelect.innerHTML = '<option value="">Unable to load stocks</option>';
          setStockDetailsMessage(data.message || `Unable to load ${exchange} ${category} stocks.`);
          return;
        }

        const records = data.rows.slice().sort((a,b) => String(a.name || a.symbol).localeCompare(String(b.name || b.symbol), undefined, {numeric:true,sensitivity:'base'}));
        if (primarySelect) {
          primarySelect.innerHTML = '<option value="">Select Stock</option>' + records.map((item) =>
            `<option value="${escapeHtml(item.symbol)}">${escapeHtml(item.name || item.symbol)} (${escapeHtml(item.symbol)})</option>`
          ).join('');
        }

        const tableRows = records.map((item) => {
          const hasChange = item.change_percent !== null && item.change_percent !== undefined && !Number.isNaN(Number(item.change_percent));
          const changeText = hasChange ? `${Number(item.change_percent) >= 0 ? '+' : ''}${formatNumber(item.change_percent)}%` : '-';
          const changeColor = hasChange && Number(item.change_percent) >= 0 ? '#16836b' : '#dc2626';
          const volumeText = item.volume === null || item.volume === undefined ? '-' : Number(item.volume).toLocaleString();
          return `<tr><td>${escapeHtml(item.name || item.symbol)}</td><td>${formatNumber(item.open_price)}</td><td>${formatNumber(item.close_price)}</td><td>${formatNumber(item.high_price)}</td><td>${formatNumber(item.low_price)}</td><td>${volumeText}</td><td style="color:${changeColor}">${changeText}</td></tr>`;
        }).join('');

        const unavailableRows = records.filter((item) =>
          item.open_price === null && item.close_price === null && item.high_price === null && item.low_price === null && item.volume === null
        );
        const unavailableNote = unavailableRows.length
          ? `<div style="margin-top:10px;color:#7c2d12;font-size:12px"><strong>Note:</strong> Data is unavailable for ${unavailableRows.map((item) => escapeHtml(item.name || item.symbol)).join(', ')}. This may be due to a newly listed, suspended, delisted, or incorrectly mapped ticker.</div>`
          : '';
        const exchangeLabel = exchange === 'BSE' ? 'BSE' : 'NSE';
        setStockDetailsMessage(
          `<div class="title">${exchangeLabel} Category: ${escapeHtml(category)} (${records.length} stocks) <button type="button" title="Refresh live market details" aria-label="Refresh ${exchangeLabel} category" onclick="onIndiaCategoryRefresh('${exchangeLabel}','${escapeURIComponent(category)}')" style="display:inline-flex;align-items:center;justify-content:center;width:28px;height:28px;cursor:pointer;border:1px solid #2563eb;background:#eff6ff;color:#2563eb;border-radius:50%;font-size:18px;line-height:1;flex:none">↻</button></div>` +
          `<table><thead><tr><th>Name</th><th>Open</th><th>Close</th><th>High</th><th>Low</th><th>Volume</th><th>Change %</th></tr></thead><tbody>${tableRows}</tbody></table>` +
          unavailableNote
        );
      } catch (error) {
        if (primarySelect) primarySelect.innerHTML = '<option value="">Unable to load stocks</option>';
        setStockDetailsMessage(`Unable to load ${exchange} ${category} stocks.`);
      }
    }

    async function loadBseCategoryDetails(category, forceRefresh = false) {
      await loadIndiaCategoryDetails('BSE', category, forceRefresh);
    }

    async function loadNseCategoryDetails(category, forceRefresh = false) {
      await loadIndiaCategoryDetails('NSE', category, forceRefresh);
    }

    async function onIndiaCategoryRefresh(exchange, encodedCategory) {
      const category = decodeURIComponent(encodedCategory);
      setStockDetailsMessage('Refreshing live market details...');
      await loadIndiaCategoryDetails(exchange, category, true);
    }
    function updateFeedbackState() {
      const textArea = document.getElementById('feedbackText');
      const sendButton = document.getElementById('feedbackSend');
      const meta = document.getElementById('feedbackMeta');

      if (textArea.value.trim().length > 0) {
        sendButton.disabled = false;
        meta.textContent = '';
      } else {
        sendButton.disabled = true;
        meta.textContent = 'Type your feedback to enable Send.';
      }
    }

    async function sendFeedback(button) {
      const textArea = document.getElementById('feedbackText');
      const feedback = textArea.value.trim();
      if (!feedback) {
        return;
      }
      button.disabled = true;
      const originalText = button.textContent;
      button.textContent = 'Sending...';

      try {
        const response = await fetch('/api/feedback', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'Accept': 'application/json',
          },
          body: JSON.stringify({ feedback }),
        });

        const data = await response.json();
        if (response.ok && data.success) {
          textArea.value = '';
          scheduleResultClear(8000);
          setActionResult('Feedback sent successfully. Thank you!', true);
        } else {
          setActionResult(data.message || 'Failed to send feedback. Please try again.', false);
        }
      } catch (error) {
        setActionResult('Error sending feedback. Please try again later.', false);
      } finally {
        button.disabled = false;
        button.textContent = originalText;
      }
    }

    function setActionResult(message, isSuccess = true) {
      const resultDiv = document.getElementById('actionResult');
      resultDiv.textContent = message;
      resultDiv.dataset.notice = isSuccess ? '1' : '0';
      resultDiv.style.color = isSuccess ? '#16836b' : '#dc2626';
      scheduleResultClear(8000);
    }

    function toggleFeedbackPanel(button) {
      const panel = document.getElementById('feedbackBox');
      const isOpen = !panel.classList.contains('hidden');
      panel.classList.toggle('hidden', isOpen);
      button.classList.toggle('active', !isOpen);

      if (!isOpen) {
        setTimeout(() => {
          const textArea = document.getElementById('feedbackText');
          textArea.focus();
          textArea.select();
        }, 100);
      }
    }

    async function refreshDashboardStatus() {
      try {
        const response = await fetch('/api/status', {headers: {'Accept':'application/json'}, redirect:'follow'});
        if (response.redirected || response.status === 302) {
          window.location.href = '/login';
          return;
        }
        const status = await response.json();
        document.getElementById('serviceStatus').textContent = status.running ? 'Running' : 'Stopped';
        document.getElementById('startedAt').textContent = formatDateTime12(status.started_at, 'Not available');
      } catch (error) {
        document.getElementById('serviceStatus').textContent = 'Unavailable';
        document.getElementById('startedAt').textContent = 'Not available';
      }
    }

    async function loadStocks(country) {
      const sequence = ++stockLoadSequence;
      const select = document.getElementById('stockSymbol');
      if (!select) return;
      try {
        const response = await fetch(`/api/stocks?country=${encodeURIComponent(country)}`, {redirect:'follow'});
        const data = await response.json();
        if (sequence !== stockLoadSequence || document.getElementById('country')?.value !== country) return;
        if (!response.ok || !data.success || !Array.isArray(data.symbols)) {
          select.innerHTML = '<option value="">No stocks available</option>';
          return;
        }
        const sortedSymbols = data.symbols.map((item) => typeof item === 'string' ? {symbol:item,name:item} : item)
          .sort((a,b) => String(a.name || a.symbol).localeCompare(String(b.name || b.symbol), undefined, {numeric:true,sensitivity:'base'}));
        select.innerHTML = '<option value="">Select Stock</option>' + sortedSymbols.map((item) =>
          `<option value="${escapeHtml(item.symbol)}">${escapeHtml(item.name || item.symbol)} (${escapeHtml(item.symbol)})</option>`
        ).join('');

        const bseCategorySelect = document.getElementById('bseCategory');
        const nseCategorySelect = document.getElementById('nseCategory');
        const nasdaqCategorySelect = document.getElementById('nasdaqCategory');
        const nyseCategorySelect = document.getElementById('nyseCategory');
        const nyseAmericanCategorySelect = document.getElementById('nyseAmericanCategory');
        const tsxCategorySelect = document.getElementById('tsxCategory');
        const tsxVentureCategorySelect = document.getElementById('tsxVentureCategory');
        const cseCategorySelect = document.getElementById('cseCategory');
        if (country === 'IN') {
          const bseCategories = (Array.isArray(data.bse_category_options) ? data.bse_category_options : []).slice().sort((a,b) => String(a).localeCompare(String(b), undefined, {sensitivity:'base'}));
          const nseCategories = (Array.isArray(data.nse_category_options) ? data.nse_category_options : []).slice().sort((a,b) => String(a).localeCompare(String(b), undefined, {sensitivity:'base'}));
          if (bseCategorySelect) bseCategorySelect.innerHTML = '<option value="">Select BSE Category</option>' + bseCategories.map((category) => `<option value="${escapeHtml(category)}">${escapeHtml(category)}</option>`).join('');
          if (nseCategorySelect) nseCategorySelect.innerHTML = '<option value="">Select NSE Category</option>' + nseCategories.map((category) => `<option value="${escapeHtml(category)}">${escapeHtml(category)}</option>`).join('');
        } else if (country === 'CA') {
          const canadaCategories = data.canada_category_options || {};
          if (tsxCategorySelect) tsxCategorySelect.innerHTML = '<option value="">Select TSX Category</option>' + (canadaCategories.TSX || []).map((category) => `<option value="${escapeHtml(category)}">${escapeHtml(category)}</option>`).join('');
          if (tsxVentureCategorySelect) tsxVentureCategorySelect.innerHTML = '<option value="">Select TSX Venture Category</option>' + (canadaCategories['TSX Venture'] || []).map((category) => `<option value="${escapeHtml(category)}">${escapeHtml(category)}</option>`).join('');
          if (cseCategorySelect) cseCategorySelect.innerHTML = '<option value="">Select CSE Category</option>' + (canadaCategories.CSE || []).map((category) => `<option value="${escapeHtml(category)}">${escapeHtml(category)}</option>`).join('');
        } else {
          const nasdaqCategories = (Array.isArray(data.nasdaq_category_options) ? data.nasdaq_category_options : []).slice().sort((a,b) => String(a).localeCompare(String(b), undefined, {sensitivity:'base'}));
          const nyseCategories = (Array.isArray(data.nyse_category_options) ? data.nyse_category_options : []).slice().sort((a,b) => String(a).localeCompare(String(b), undefined, {sensitivity:'base'}));
          const nyseAmericanCategories = (Array.isArray(data.nyse_american_category_options) ? data.nyse_american_category_options : []).slice().sort((a,b) => String(a).localeCompare(String(b), undefined, {sensitivity:'base'}));
          if (nasdaqCategorySelect) nasdaqCategorySelect.innerHTML = '<option value="">Select NASDAQ Category</option>' + nasdaqCategories.map((category) => `<option value="${escapeHtml(category)}">${escapeHtml(category)}</option>`).join('');
          if (nyseCategorySelect) nyseCategorySelect.innerHTML = '<option value="">Select NYSE Category</option>' + nyseCategories.map((category) => `<option value="${escapeHtml(category)}">${escapeHtml(category)}</option>`).join('');
          if (nyseAmericanCategorySelect) nyseAmericanCategorySelect.innerHTML = '<option value="">Select NYSE American Category</option>' + nyseAmericanCategories.map((category) => `<option value="${escapeHtml(category)}">${escapeHtml(category)}</option>`).join('');
        }
      } catch (error) {
        if (sequence === stockLoadSequence) select.innerHTML = '<option value="">Unable to load stocks</option>';
      }
    }

    async function loadEtfs(country) {
      const select = document.getElementById('etfSymbol');
      if (!select) return;
      select.value = '';
      try {
        const response = await fetch(`/api/etfs?country=${encodeURIComponent(country)}`, {redirect:'follow'});
        const data = await response.json();
        if (!response.ok || !data.success || !Array.isArray(data.etfs)) {
          select.innerHTML = '<option value="">No ETFs available</option>';
          return;
        }
        select.innerHTML = '<option value="">Select ETF</option>' + data.etfs.map((item) =>
          `<option value="${escapeHtml(item.symbol)}">${escapeHtml(item.name || item.symbol)} (${escapeHtml(item.symbol)})</option>`
        ).join('');
      } catch (error) {
        select.innerHTML = '<option value="">Unable to load ETFs</option>';
      }
    }

    function setCountry(country) {
      const countrySelect = document.getElementById('country');
      if (countrySelect) countrySelect.value = country;
      const isIndia = country === 'IN';
      const isCanada = country === 'CA';
      const bseRow = document.getElementById('bseRow');
      const nseRow = document.getElementById('nseRow');
      const nasdaqRow = document.getElementById('nasdaqRow');
      const nyseRow = document.getElementById('nyseRow');
      const nyseAmericanRow = document.getElementById('nyseAmericanRow');
      const tsxRow = document.getElementById('tsxRow');
      const tsxVentureRow = document.getElementById('tsxVentureRow');
      const cseRow = document.getElementById('cseRow');
      if (bseRow) bseRow.classList.toggle('hidden', !isIndia);
      if (nseRow) nseRow.classList.toggle('hidden', !isIndia);
      if (nasdaqRow) nasdaqRow.classList.toggle('hidden', country !== 'US');
      if (nyseRow) nyseRow.classList.toggle('hidden', country !== 'US');
      if (nyseAmericanRow) nyseAmericanRow.classList.toggle('hidden', country !== 'US');
      if (tsxRow) tsxRow.classList.toggle('hidden', !isCanada);
      if (tsxVentureRow) tsxVentureRow.classList.toggle('hidden', !isCanada);
      if (cseRow) cseRow.classList.toggle('hidden', !isCanada);
      hideStockDetails(); hideStockChart(); hideCompanyInfo();
      fetch('/api/country', {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({country})}).catch(() => {});
      loadStocks(country);
      loadEtfs(country);
      const portfolioPanel = document.getElementById('portfolioPanel');
      if (portfolioPanel && !portfolioPanel.classList.contains('hidden')) {
        loadWatchlistPortfolio(country);
      }
    }
    function initDashboard() {
      window.onload = null;
      fetch('/api/status', {headers: {'Accept':'application/json'}, redirect:'follow'})
        .then((response) => response.json())
        .then((status) => {
          document.getElementById('serviceStatus').textContent = status.running ? 'Running' : 'Stopped';
          document.getElementById('startedAt').textContent = formatDateTime12(status.started_at, 'Not available');
        })
        .catch(() => {
          document.getElementById('serviceStatus').textContent = 'Unavailable';
          document.getElementById('startedAt').textContent = 'Not available';
        });

      try {
        const countrySelect = document.getElementById('country');
        const defaultCountry = countrySelect && countrySelect.value ? countrySelect.value : 'US';
        if (countrySelect) countrySelect.value = defaultCountry;
        setCountry(defaultCountry);
      } catch (error) {
        console.warn('Stock initialization failed:', error);
      }

      const stockSelect = document.getElementById('stockSymbol');
      if (stockSelect) {
        stockSelect.addEventListener('mouseenter', showMostActiveTooltip);
        stockSelect.addEventListener('mouseleave', hideMostActiveTooltip);
        stockSelect.addEventListener('focus', showMostActiveTooltip);
        stockSelect.addEventListener('blur', hideMostActiveTooltip);
      }

      const etfSelect = document.getElementById('etfSymbol');
      if (etfSelect) {
        etfSelect.addEventListener('mouseenter', showMostActiveEtfTooltip);
        etfSelect.addEventListener('mouseleave', hideMostActiveEtfTooltip);
        etfSelect.addEventListener('focus', showMostActiveEtfTooltip);
        etfSelect.addEventListener('blur', hideMostActiveEtfTooltip);
      }
    }

    window.addEventListener('DOMContentLoaded', initDashboard);


    function showMostActiveTooltip() {
      const select = document.getElementById('stockSymbol');
      const tooltip = document.getElementById('stockActiveTooltip');
      if (!select || !tooltip) return;

      tooltip.textContent = 'Most active stocks';
      tooltip.classList.remove('hidden');
      const rect = select.getBoundingClientRect();
      tooltip.style.left = `${rect.left}px`;
      tooltip.style.top = `${rect.bottom + 6}px`;
    }

    function hideMostActiveTooltip() {
      const tooltip = document.getElementById('stockActiveTooltip');
      if (tooltip) tooltip.classList.add('hidden');
    }

    function showMostActiveEtfTooltip() {
      const select = document.getElementById('etfSymbol');
      const tooltip = document.getElementById('etfActiveTooltip');
      if (!select || !tooltip) return;

     
      tooltip.textContent = 'Most active ETFs';
      tooltip.classList.remove('hidden');
      const rect = select.getBoundingClientRect();
      tooltip.style.left = `${rect.left}px`;
      tooltip.style.top = `${rect.bottom + 6}px`;
    }

    function hideMostActiveEtfTooltip() {
      const tooltip = document.getElementById('etfActiveTooltip');
      if (tooltip) tooltip.classList.add('hidden');
    }

    async function loadSelectedStock() {
      const symbol = getSelectedSymbol();
      if (!symbol) {
        hideStockDetails();
        hideStockChart();
        hideCompanyInfo();
        return;
      }
      showStockDetails(symbol);
      showStockChart(symbol);
      loadCompanyInfo(symbol);
    }

    async function showStockDetails(symbol) {
      const countrySelect = document.getElementById('country');
      const selectedCountry = countrySelect ? countrySelect.value : 'US';
      try {
        const response = await fetch(`/api/stock-details?symbol=${encodeURIComponent(symbol)}&country=${encodeURIComponent(selectedCountry)}`, {headers: {'Accept':'application/json'}, redirect:'follow'});
        const details = await response.json();
        if (!response.ok || !details.success) {
          setStockDetailsMessage(details.message || 'Stock details not available.');
          return;
        }
        const fields = [
          ['Symbol', details.symbol], ['Name', details.name],
          ['Exchange', symbol.toUpperCase().endsWith('.TO') ? 'TSX' : symbol.toUpperCase().endsWith('.V') ? 'TSX Venture' : symbol.toUpperCase().endsWith('.CN') || selectedCountry === 'CA' ? 'CSE' : symbol.toUpperCase().endsWith('.BO') ? 'BSE' : symbol.toUpperCase().endsWith('.NS') ? 'NSE' : 'NASDAQ/NYSE'],
          ['Country', selectedCountry === 'IN' ? 'India' : selectedCountry === 'CA' ? 'Canada' : 'United States'],
          ['Latest Date', details.latest_date], ['Open', details.open_price], ['Close', details.close_price],
          ['High', details.high_price], ['Low', details.low_price], ['Volume', details.volume],
          ['Change', details.change], ['Change %', details.change_percent != null ? `${details.change_percent}%` : '-'],
        ];
        const itemsHtml = fields.map(([label, value]) => {
          const numeric = Number(label === 'Change %' ? String(value).replace('%','') : value);
          const changeClass = label === 'Change' || label === 'Change %'
            ? (!Number.isFinite(numeric) || numeric === 0 ? 'stock-change-neutral' : numeric > 0 ? 'stock-change-positive' : 'stock-change-negative')
            : '';
          return `<div class="company-item"><strong>${escapeHtml(label)}:</strong> <span class="${changeClass}">${escapeHtml(value == null || value === '' ? '-' : value)}</span></div>`;
        }).join('');
        setStockDetailsMessage(`<div class="title">${isEtfSelection() ? 'ETF Details for' : 'Stock Details for'} ${escapeHtml(details.name || details.symbol)}</div><div class="stock-grid">${itemsHtml}</div>`);
      } catch (error) {
        setStockDetailsMessage('Stock details are temporarily unavailable.');
      }
    }

    function showStockChart(symbol) {
      const chartBox = document.getElementById('stockChartBox');
      const chartStatus = document.getElementById('stockChartStatus');
      const chartTitle = document.getElementById('stockChartTitle');
      const chartSvg = document.getElementById('stockChartSvg');
      const chartMeta = document.getElementById('stockChartMeta');
      chartBox.classList.remove('hidden');
      chartStatus.textContent = 'Loading chart data...';
      chartTitle.textContent = `${isEtfSelection() ? 'ETF Price Chart for' : 'Stock Price Chart for'} ${escapeHtml(symbol)}`;
      chartSvg.innerHTML = '';
      chartMeta.innerHTML = '';
      fetch(`/api/stock-history?symbol=${encodeURIComponent(symbol)}`, {headers: {'Accept':'application/json'}, redirect:'follow'})
        .then((response) => response.json())
        .then((data) => {
          if (!data.success || !Array.isArray(data.points)) { chartStatus.textContent = 'Failed to load chart data.'; return; }
          renderStockChart(data.points);
          chartStatus.textContent = '';
        })
        .catch(() => { chartStatus.textContent = 'Error loading chart data.'; });
    }

    async function onCanadaExchangeCategoryChange(exchange, forceRefresh = false) {
      clearEtfSelection();

      const primarySelect = document.getElementById('stockSymbol');
      const tsxSelect = document.getElementById('tsxCategory');
      const tsxVentureSelect = document.getElementById('tsxVentureCategory');
      const cseSelect = document.getElementById('cseCategory');
      let category = '';
      if (exchange === 'TSX') category = tsxSelect ? tsxSelect.value : '';
      else if (exchange === 'TSX Venture') category = tsxVentureSelect ? tsxVentureSelect.value : '';
      else if (exchange === 'CSE') category = cseSelect ? cseSelect.value : '';
      if (!category) return;

      if (primarySelect) primarySelect.innerHTML = '<option value="">Loading Canada exchange category...</option>';
      setStockDetailsMessage(`Loading ${exchange} category: ${category}...`);
      hideStockChart(); hideCompanyInfo();

      try {
        const response = await fetch(`/api/canada-exchange-category?exchange=${encodeURIComponent(exchange)}&category=${encodeURIComponent(category)}${forceRefresh ? '&refresh=true' : ''}`, {redirect:'follow'});
        const data = await response.json();
        if (!response.ok || !data.success || !Array.isArray(data.records)) {
          if (primarySelect) primarySelect.innerHTML = '<option value="">Unable to load stocks</option>';
          setStockDetailsMessage(data.message || `Unable to load ${exchange} ${category} stocks.`);
          return;
        }
        const records = data.records.slice().sort((a,b) => String(a.name || a.symbol).localeCompare(String(b.name || b.symbol), undefined, {numeric:true,sensitivity:'base'}));
        categoryTableState.canada = {category, exchange, rows: records, sortKey: null, sortDirection: 'asc'};
        if (primarySelect) primarySelect.innerHTML = '<option value="">Select Stock</option>' + records.map((item) =>
          `<option value="${escapeHtml(item.symbol)}">${escapeHtml(item.name || item.symbol)} (${escapeHtml(item.symbol)})</option>`
        ).join('');
        const tableRows = records.map((item) => {
          const changePercent = item.change_percent;
          const hasChange = changePercent !== null && changePercent !== undefined && !Number.isNaN(Number(changePercent));
          const changeText = hasChange ? `${Number(changePercent) >= 0 ? '+' : ''}${formatNumber(changePercent)}%` : '-';
          const changeColor = hasChange && Number(changePercent) >= 0 ? '#16836b' : '#dc2626';
          const volumeText = item.volume === null || item.volume === undefined ? '-' : Number(item.volume).toLocaleString();
          const nameHtml = `<button type="button" onclick="selectCategoryStock('${escapeHtml(item.symbol)}')" style="border:0;background:transparent;color:#2563eb;font-weight:700;padding:0;cursor:pointer;text-align:left">${escapeHtml(item.name || item.symbol)}</button>`;
          return `<tr><td>${nameHtml}</td><td>${formatNumber(item.open_price)}</td><td>${formatNumber(item.close_price)}</td><td>${formatNumber(item.high_price)}</td><td>${formatNumber(item.low_price)}</td><td>${volumeText}</td><td style="color:${changeColor}">${changeText}</td></tr>`;
        }).join('');
        setStockDetailsMessage(
          `<div class="title">${escapeHtml(exchange)} Category: ${escapeHtml(category)} (${records.length} stocks) ` +
          `<button type="button" class="canada-category-refresh" data-exchange="${escapeHtml(exchange)}" title="Refresh live market details" aria-label="Refresh ${escapeHtml(exchange)} category" style="display:inline-flex;align-items:center;justify-content:center;width:28px;height:28px;cursor:pointer;border:1px solid #2563eb;background:#eff6ff;color:#2563eb;border-radius:50%;font-size:18px;line-height:1;flex:none">↻</button></div>` +
          `<table><thead><tr>` +
          `<th><button type="button" data-sort-key="name" class="canada-sort" style="border:0;background:transparent;color:inherit;font-weight:700;padding:4px;cursor:pointer">Name ↕</button></th>` +
          `<th><button type="button" data-sort-key="open" data-sort-numeric="1" class="canada-sort" style="border:0;background:transparent;color:inherit;font-weight:700;padding:4px;cursor:pointer">Open ↕</button></th>` +
          `<th><button type="button" data-sort-key="close" data-sort-numeric="1" class="canada-sort" style="border:0;background:transparent;color:inherit;font-weight:700;padding:4px;cursor:pointer">Close ↕</button></th>` +
          `<th><button type="button" data-sort-key="high" data-sort-numeric="1" class="canada-sort" style="border:0;background:transparent;color:inherit;font-weight:700;padding:4px;cursor:pointer">High ↕</button></th>` +
          `<th><button type="button" data-sort-key="low" data-sort-numeric="1" class="canada-sort" style="border:0;background:transparent;color:inherit;font-weight:700;padding:4px;cursor:pointer">Low ↕</button></th>` +
          `<th><button type="button" data-sort-key="volume" data-sort-numeric="1" class="canada-sort" style="border:0;background:transparent;color:inherit;font-weight:700;padding:4px;cursor:pointer">Volume ↕</button></th>` +
          `<th><button type="button" data-sort-key="change" data-sort-numeric="1" class="canada-sort" style="border:0;background:transparent;color:inherit;font-weight:700;padding:4px;cursor:pointer">Change % ↕</button></th>` +
          `</tr></thead><tbody>${tableRows}</tbody></table>`
        );
      } catch (error) {
        if (primarySelect) primarySelect.innerHTML = '<option value="">Unable to load stocks</option>';
        setStockDetailsMessage(`Unable to load ${exchange} category data.`);
      }
    }

    document.addEventListener('click', (event) => {
      const sortButton = event.target.closest('.canada-sort');
      if (sortButton) {
        sortCanadaCategoryTable(sortButton.dataset.sortKey, sortButton.dataset.sortNumeric === '1');
        return;
      }
      const refreshButton = event.target.closest('.canada-category-refresh');
      if (refreshButton) {
        onCanadaExchangeCategoryChange(refreshButton.dataset.exchange, true);
      }
    });

    let portfolioLoadSequence = 0;

    function togglePortfolioPanel(button) {
      const panel = document.getElementById('portfolioPanel');
      if (!panel) return;
      const opening = panel.classList.contains('hidden');
      panel.classList.toggle('hidden', !opening);
      if (button) button.classList.toggle('active', opening);
      if (opening) {
        const country = document.getElementById('country')?.value || 'US';
        loadWatchlistPortfolio(country);
      }
    }

    function togglePortfolioTab(button, tab) {
      document.querySelectorAll('.portfolio-tab').forEach((item) => item.classList.remove('active'));
      if (button) button.classList.add('active');
      document.getElementById('watchlistSection')?.classList.toggle('hidden', tab !== 'watchlist');
      document.getElementById('portfolioSection')?.classList.toggle('hidden', tab !== 'portfolio');
    }

    function getSelectedInstrument() {
      const stock = document.getElementById('stockSymbol');
      const etf = document.getElementById('etfSymbol');
      if (etf && etf.value) {
        const option = etf.options[etf.selectedIndex];
        return {symbol: etf.value, name: option ? option.text.replace(/\s*\([^)]*\)\s*$/, '').trim() : etf.value, instrument_type: 'ETF'};
      }
      if (stock && stock.value) {
        const option = stock.options[stock.selectedIndex];
        return {symbol: stock.value, name: option ? option.text.replace(/\s*\([^)]*\)\s*$/, '').trim() : stock.value, instrument_type: 'Stock'};
      }
      return null;
    }

    function countryCurrency(country) {
      return country === 'IN' ? 'INR' : country === 'CA' ? 'CAD' : 'USD';
    }

    function formatMoney(value, country) {
      if (value === null || value === undefined || value === '' || Number.isNaN(Number(value))) return '-';
      try {
        return new Intl.NumberFormat(undefined, {style: 'currency', currency: countryCurrency(country), maximumFractionDigits: 2}).format(Number(value));
      } catch (error) {
        return formatNumber(value, 2);
      }
    }

    function signedNumber(value) {
      if (value === null || value === undefined || value === '' || Number.isNaN(Number(value))) return '-';
      const number = Number(value);
      return `${number >= 0 ? '+' : ''}${formatNumber(number, 2)}`;
    }

    async function loadWatchlistPortfolio(country) {
      const sequence = ++portfolioLoadSequence;
      const panel = document.getElementById('portfolioPanel');
      if (!panel || panel.classList.contains('hidden')) return;
      try {
        const response = await fetch(`/api/watchlist-portfolio?country=${encodeURIComponent(country)}`, {redirect: 'follow'});
        const data = await response.json();
        if (sequence !== portfolioLoadSequence) return;
        if (!response.ok || !data.success) {
          document.getElementById('watchlistStatus').textContent = data.message || 'Unable to load portfolio data.';
          document.getElementById('portfolioStatus').textContent = data.message || 'Unable to load portfolio data.';
          return;
        }
        renderWatchlist(data, country);
        renderPortfolio(data, country);
      } catch (error) {
        document.getElementById('watchlistStatus').textContent = 'Unable to load watchlist and portfolio.';
        document.getElementById('portfolioStatus').textContent = 'Unable to load watchlist and portfolio.';
      }
    }

    function renderWatchlist(data, country) {
      const rows = Array.isArray(data.watchlist) ? data.watchlist : [];
      let positive = 0;
      let negative = 0;
      const summary = document.getElementById('watchlistSummary');
      const tbody = document.querySelector('#watchlistTable tbody');
      if (summary) {
        rows.forEach((item) => {
          const change = Number(item.quote?.change_percent || 0);
          if (change > 0) positive += 1;
          if (change < 0) negative += 1;
        });
        summary.innerHTML = `
          <div class="portfolio-summary-card">Instruments<strong>${rows.length}</strong></div>
          <div class="portfolio-summary-card">Gainers<strong class="portfolio-positive">${positive}</strong></div>
          <div class="portfolio-summary-card">Decliners<strong class="portfolio-negative">${negative}</strong></div>`;
      }
      if (!tbody) return;
      if (!rows.length) {
        tbody.innerHTML = '<tr><td colspan="8"><div class="portfolio-empty">No watchlist instruments for this country.</div></td></tr>';
        return;
      }
      tbody.innerHTML = rows.map((item) => {
        const quote = item.quote || null;
        const change = quote ? Number(quote.change) : null;
        const changePercent = quote ? Number(quote.change_percent) : null;
        const changeClass = changePercent === null || Number.isNaN(changePercent) || changePercent === 0 ? 'stock-change-neutral' : changePercent > 0 ? 'stock-change-positive' : 'stock-change-negative';
        const exchange = item.symbol?.toUpperCase().endsWith('.NS') ? 'NSE' : item.symbol?.toUpperCase().endsWith('.BO') ? 'BSE' : item.symbol?.toUpperCase().endsWith('.TO') ? 'TSX' : item.symbol?.toUpperCase().endsWith('.V') ? 'TSX Venture' : item.symbol?.toUpperCase().endsWith('.CN') ? 'CSE' : 'NASDAQ/NYSE';
        return `<tr>
          <td>${escapeHtml(item.instrument_type)}</td><td>${escapeHtml(item.symbol)}</td><td>${escapeHtml(item.name || item.symbol)}</td>
          <td>${escapeHtml(country)}</td><td>${quote ? formatMoney(quote.price, country) : '-'}</td>
          <td class="${changeClass}">${change === null ? '-' : signedNumber(change)}</td>
          <td class="${changeClass}">${changePercent === null || Number.isNaN(changePercent) ? '-' : signedNumber(changePercent) + '%'}</td>
          <td><button type="button" class="portfolio-remove" onclick="removeWatchlistItem('${escapeHtml(item.key)}')">Remove</button></td>
        </tr>`;
      }).join('');
    }

    function renderPortfolio(data, country) {
      const summary = data.summary || {};
      const summaryBox = document.getElementById('portfolioSummary');
      if (summaryBox) {
        const unrealized = Number(summary.unrealized_gain || 0);
        const realized = Number(summary.realized_gain || 0);
        summaryBox.innerHTML = `
          <div class="portfolio-summary-card">Market Value<strong>${formatMoney(summary.total_market_value, country)}</strong></div>
          <div class="portfolio-summary-card">Cost Basis<strong>${formatMoney(summary.total_cost_basis, country)}</strong></div>
          <div class="portfolio-summary-card">Unrealized Gain<strong class="${unrealized >= 0 ? 'portfolio-positive' : 'portfolio-negative'}">${formatMoney(unrealized, country)}</strong></div>
          <div class="portfolio-summary-card">Realized Gain<strong class="${realized >= 0 ? 'portfolio-positive' : 'portfolio-negative'}">${formatMoney(realized, country)}</strong></div>
          <div class="portfolio-summary-card">Dividends<strong>${formatMoney(summary.dividends, country)}</strong></div>
          <div class="portfolio-summary-card">Holdings<strong>${summary.holding_count || 0}</strong></div>`;
      }

      const holdingsBody = document.querySelector('#portfolioTable tbody');
      const holdings = Array.isArray(data.holdings) ? data.holdings : [];
      if (holdingsBody) {
        if (!holdings.length) {
          holdingsBody.innerHTML = '<tr><td colspan="13"><div class="portfolio-empty">No open holdings. Add a buy transaction to begin.</div></td></tr>';
        } else {
          holdingsBody.innerHTML = holdings.map((item) => {
            const gain = Number(item.unrealized_gain || 0);
            const gainPercent = Number(item.unrealized_gain_percent || 0);
            const gainClass = gain >= 0 ? 'portfolio-positive' : 'portfolio-negative';
            return `<tr>
              <td>${escapeHtml(item.instrument_type)}</td><td>${escapeHtml(item.symbol)}</td><td>${escapeHtml(item.name || item.symbol)}</td>
              <td>${escapeHtml(item.country)}</td><td>${formatNumber(item.quantity, 8)}</td>
              <td>${formatMoney(item.average_cost, country)}</td><td>${formatMoney(item.cost_basis, country)}</td>
              <td>${formatMoney(item.current_price, country)}</td><td>${formatMoney(item.market_value, country)}</td>
              <td class="${gainClass}">${formatMoney(gain, country)}</td><td class="${gainClass}">${signedNumber(gainPercent)}%</td>
              <td>${formatMoney(item.realized_gain, country)}</td><td>${formatNumber(item.allocation_percent, 2)}%</td>
            </tr>`;
          }).join('');
        }
      }

      const transactionBody = document.querySelector('#transactionTable tbody');
      const transactions = Array.isArray(data.transactions) ? data.transactions : [];
      if (transactionBody) {
        if (!transactions.length) {
          transactionBody.innerHTML = '<tr><td colspan="9"><div class="portfolio-empty">No transactions recorded for this country.</div></td></tr>';
        } else {
          transactionBody.innerHTML = transactions.map((item) => `<tr>
            <td>${escapeHtml(item.transaction_date)}</td><td>${escapeHtml(item.transaction_type)}</td>
            <td>${escapeHtml(item.instrument_type)}</td><td>${escapeHtml(item.symbol)}</td><td>${escapeHtml(item.name || item.symbol)}</td>
            <td>${formatNumber(item.quantity, 8)}</td><td>${formatMoney(item.price, country)}</td><td>${formatMoney(item.fees, country)}</td>
            <td><button type="button" class="portfolio-remove" onclick="removePortfolioTransaction('${escapeHtml(item.id)}')">Delete</button></td>
          </tr>`).join('');
        }
      }
    }

    async function addSelectedToWatchlist() {
      const selected = getSelectedInstrument();
      if (!selected) {
        document.getElementById('watchlistStatus').textContent = 'Select a Stock or ETF first.';
        return;
      }
      const country = document.getElementById('country')?.value || 'US';
      const response = await fetch('/api/watchlist', {
        method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({...selected, country})
      });
      const data = await response.json();
      document.getElementById('watchlistStatus').textContent = data.message || (data.success ? 'Saved.' : 'Unable to save.');
      if (data.success) loadWatchlistPortfolio(country);
    }

    async function removeWatchlistItem(key) {
      const country = document.getElementById('country')?.value || 'US';
      const response = await fetch('/api/watchlist', {
        method: 'DELETE', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({key})
      });
      const data = await response.json();
      document.getElementById('watchlistStatus').textContent = data.message || 'Updated.';
      if (data.success) loadWatchlistPortfolio(country);
    }

    function toggleTransactionForm() {
      const form = document.getElementById('transactionForm');
      if (!form) return;
      form.classList.toggle('hidden');
      if (!form.classList.contains('hidden')) {
        const selected = getSelectedInstrument();
        if (selected) {
          document.getElementById('transactionSymbol').value = selected.symbol;
          document.getElementById('transactionName').value = selected.name;
          document.getElementById('transactionInstrumentType').value = selected.instrument_type;
        }
        document.getElementById('transactionDate').value = new Date().toISOString().slice(0, 10);
      }
    }

    async function savePortfolioTransaction(event) {
      event.preventDefault();
      const country = document.getElementById('country')?.value || 'US';
      const payload = {
        country,
        transaction_type: document.getElementById('transactionType').value,
        instrument_type: document.getElementById('transactionInstrumentType').value,
        symbol: document.getElementById('transactionSymbol').value,
        name: document.getElementById('transactionName').value,
        quantity: document.getElementById('transactionQuantity').value,
        price: document.getElementById('transactionPrice').value,
        fees: document.getElementById('transactionFees').value,
        transaction_date: document.getElementById('transactionDate').value,
      };
      const response = await fetch('/api/portfolio/transactions', {
        method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload)
      });
      const data = await response.json();
      document.getElementById('portfolioStatus').textContent = data.message || 'Transaction updated.';
      if (data.success) {
        event.target.reset();
        event.target.classList.add('hidden');
        loadWatchlistPortfolio(country);
      }
    }

    async function removePortfolioTransaction(transactionId) {
      if (!transactionId) return;
      const country = document.getElementById('country')?.value || 'US';
      const response = await fetch(`/api/portfolio/transactions/${encodeURIComponent(transactionId)}`, {method: 'DELETE'});
      const data = await response.json();
      document.getElementById('portfolioStatus').textContent = data.message || 'Transaction deleted.';
      if (data.success) loadWatchlistPortfolio(country);
    }

    function clearEtfSelection() {
      const etfSelect = document.getElementById('etfSymbol');
      if (etfSelect) etfSelect.value = '';
    }

    function isEtfSelection() {
      const etfSelect = document.getElementById('etfSymbol');
      return Boolean(etfSelect && etfSelect.value);
    }

    function scheduleInstrumentSearch(type) {
      const inputId = type === 'Stock' ? 'stockSearchInput' : 'etfSearchInput';
      const resultsId = type === 'Stock' ? 'stockSearchResults' : 'etfSearchResults';
      const input = document.getElementById(inputId);
      const query = input.value.trim();
      const resultsContainer = document.getElementById(resultsId);
      const countryContext = document.getElementById('country')?.value || 'US';

      window.instrumentSearchTimers ||= {};
      window.instrumentSearchControllers ||= {};
      if (window.instrumentSearchTimers[type]) clearTimeout(window.instrumentSearchTimers[type]);
      if (window.instrumentSearchControllers[type]) window.instrumentSearchControllers[type].abort();

      if (!query) {
        resultsContainer.innerHTML = '';
        return;
      }

      window.instrumentSearchTimers[type] = setTimeout(() => {
        const controller = new AbortController();
        window.instrumentSearchControllers[type] = controller;
        fetch(`/api/instrument-search?instrument_type=${encodeURIComponent(type)}&q=${encodeURIComponent(query)}&country=${encodeURIComponent(countryContext)}&limit=50`, {method:'GET', headers:{'Accept':'application/json'}, redirect:'follow', signal:controller.signal})
          .then((response) => response.json())
          .then((data) => {
            const searchResults = Array.isArray(data.results) ? data.results : (Array.isArray(data.records) ? data.records : null);
            if (!data.success || !searchResults) {
              resultsContainer.innerHTML = '<div style="padding:8px;color:#dc2626">No results found.</div>';
              return;
            }
            if (searchResults.length === 0) {
              resultsContainer.innerHTML = '<div style="padding:8px;color:#64748b">No relevant matches found.</div>';
              return;
            }
            resultsContainer.innerHTML = searchResults.map((item) => {
              const name = item.name || item.symbol;
              const displayName = `${name} (${item.symbol})`;
              return `<div class="portfolio-search-result" onclick="selectInstrument('${escapeHtml(item.symbol)}', '${type}')">
                <div class="portfolio-search-result-main">
                  <div class="portfolio-search-result-name">${escapeHtml(name)}</div>
                  <div class="portfolio-search-result-symbol">${escapeHtml(item.symbol)}</div>
                </div>
                <div class="portfolio-search-add" onclick="event.stopPropagation(); addToWatchlist('${escapeHtml(item.symbol)}', '${type}')">+</div>
              </div>`;
            }).join('');
          })
          .catch((error) => {
            if (error?.name === 'AbortError') return;
            resultsContainer.innerHTML = '<div style="padding:8px;color:#dc2626">Error loading results.</div>';
          });
      }, 300);
    }

    function selectInstrument(symbol, type, name) {
      const stockSelect = document.getElementById('stockSymbol');
      const etfSelect = document.getElementById('etfSymbol');
      if (!symbol) return;

      if (type === 'Stock' && stockSelect) {
        if (!Array.from(stockSelect.options).some((option) => option.value === symbol)) {
          stockSelect.add(new Option(`${name || symbol} (${symbol})`, symbol));
        }
        stockSelect.value = symbol;
        stockSelect.dispatchEvent(new Event('change', {bubbles: true}));
      } else if (type === 'ETF' && etfSelect) {
        if (!Array.from(etfSelect.options).some((option) => option.value === symbol)) {
          etfSelect.add(new Option(`${name || symbol} (${symbol})`, symbol));
        }
        etfSelect.value = symbol;
        etfSelect.dispatchEvent(new Event('change', {bubbles: true}));
      }

      const inputId = type === 'Stock' ? 'stockSearchInput' : 'etfSearchInput';
      const resultsId = type === 'Stock' ? 'stockSearchResults' : 'etfSearchResults';
      const input = document.getElementById(inputId);
      const results = document.getElementById(resultsId);
      if (input) input.value = name || symbol;
      if (results) results.innerHTML = '';
    }

    async function addToWatchlist(symbol, instrumentType) {
      const activeSearchType = instrumentType === 'ETF' ? 'ETF' : 'Stock';
      const select = document.getElementById(activeSearchType === 'ETF' ? 'etfSymbol' : 'stockSymbol');
      const option = select ? Array.from(select.options).find((item) => item.value === symbol) : null;
      const country = document.getElementById('country')?.value || 'US';
      const response = await fetch('/api/watchlist', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({country, instrument_type: activeSearchType, symbol}),
      });
      const data = await response.json();
      document.getElementById('watchlistStatus').textContent = data.message || (data.success ? 'Saved.' : 'Unable to save.');
      if (data.success) loadWatchlistPortfolio(country);
    }
  </script>
</body>
</html>
'''
