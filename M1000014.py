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
            <option value="IN">India</option>
            <option value="US">United States</option>
          </select>
        </div>
        <div class="header-buttons">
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
      <div id="bseRow" class="bse-row hidden">
        <label for="bseCategory" style="font-weight:bold">BSE:</label>
        <select id="bseCategory" onchange="onBseCategoryChange()"></select>
      </div>
      <div id="nseRow" class="bse-row hidden">
        <label for="nseCategory" style="font-weight:bold">NSE:</label>
        <select id="nseCategory" onchange="onNseCategoryChange()"></select>
      </div>
      <div class="grid hidden stock-timing" id="cards"></div>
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
  </main>
  <script>
    let resultClearTimer = null;
    let loadedStocksCountry = null;
    let activeTimingLabel = null;
    let chartState = null;
    let activeCategoryExchange = null;
    const categoryTableState = {
      bse: {category: '', rows: [], sortKey: null, sortDirection: 'asc'},
      nse: {category: '', rows: [], sortKey: null, sortDirection: 'asc'}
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
      title.textContent = `${data.symbol} Company Info`;

      const locationParts = [toText(data.city, ''), toText(data.state, ''), toText(data.country, '')].filter(Boolean);
      const location = locationParts.length ? locationParts.join(', ') : '-';
      const website = toText(data.website);
      const modelBadge = renderConfidenceBadge(data.business_model_confidence, data.business_model_confidence_reason);

      const fields = [
        ['Stock/Company Name', toText(data.company_name)],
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

      const itemsHtml = fields.map(([label, value]) =>
        `<div class="company-item"><strong>${escapeHtml(label)}:</strong> ${value}</div>`
      ).join('');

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
      return document.getElementById('stockSymbol').value;
    }

    function onPrimaryStockChange() {
      const categorySelect = document.getElementById('bseCategory');
      const nseCategorySelect = document.getElementById('nseCategory');
      if (categorySelect) {
        categorySelect.value = '';
      }
      if (nseCategorySelect) {
        nseCategorySelect.value = '';
      }
      loadSelectedStock();
    }

    function onBseCategoryChange() {
      const categorySelect = document.getElementById('bseCategory');
      const category = categorySelect ? categorySelect.value : '';

      const nseCategorySelect = document.getElementById('nseCategory');
      if (nseCategorySelect) nseCategorySelect.value = '';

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
      loadBseCategoryDetails(category, true);
    }

    function onNseCategoryChange() {
      const categorySelect = document.getElementById('nseCategory');
      const category = categorySelect ? categorySelect.value : '';
      const primarySelect = document.getElementById('stockSymbol');
      if (primarySelect) primarySelect.value = '';
      const bseSelect = document.getElementById('bseCategory');
      if (bseSelect) bseSelect.value = '';
      if (!category) {
        hideStockDetails(); hideStockChart(); hideCompanyInfo(); return;
      }
      activeCategoryExchange = 'nse';
      loadNseCategoryDetails(category, true);
    }

    async function loadBseCategoryDetails(category, forceRefresh=false) {
      setStockDetailsMessage('Loading category stock details...');
      hideStockChart();
      hideCompanyInfo();
      try {
        const refreshQuery = forceRefresh ? '&refresh=true' : '';
        const response = await fetch(`/api/bse-category-details?category=${encodeURIComponent(category)}${refreshQuery}`, {
          headers: {'Accept': 'application/json'},
          redirect: 'follow'
        });
        if (response.redirected || response.status === 302) {
          window.location.href = '/login';
          return;
        }
        const data = await response.json();
        if (!response.ok || !data.success) {
          setStockDetailsMessage(data.message || 'Unable to load BSE category details.');
          return;
        }

        const rows = Array.isArray(data.rows) ? data.rows : [];
        if (!rows.length) {
          setStockDetailsMessage(`No recent stock data available for category: ${category}`);
          return;
        }

        const tableRows = rows.map((item) => {
          const hasChange = item.change !== null && item.change !== undefined && !Number.isNaN(Number(item.change));
          const changeColor = hasChange && Number(item.change) >= 0 ? '#16836b' : '#dc2626';
          const changePrefix = hasChange && Number(item.change) >= 0 ? '+' : '';
          const volumeText = item.volume === null || item.volume === undefined ? '-' : Number(item.volume || 0).toLocaleString();
          const changeText = hasChange
            ? `${changePrefix}${formatNumber(item.change)} (${changePrefix}${formatNumber(item.change_percent)}%)`
            : '-';
          return (
            `<tr>` +
            `<td>${item.name}</td>` +
            `<td>${item.latest_date}</td>` +
            `<td>${formatNumber(item.open_price)}</td>` +
            `<td>${formatNumber(item.close_price)}</td>` +
            `<td>${formatNumber(item.high_price)}</td>` +
            `<td>${formatNumber(item.low_price)}</td>` +
            `<td>${volumeText}</td>` +
            `<td style="color:${changeColor}">${changeText}</td>` +
            `</tr>`
          );
        }).join('');

        const unavailableRows = rows.filter((item) =>
          item.open_price === null && item.close_price === null && item.high_price === null && item.low_price === null && item.volume === null
        );
        const unavailableNote = unavailableRows.length
          ? `<div style="margin-top:10px;color:#7c2d12;font-size:12px"><strong>Note:</strong> Live details are unavailable for ${unavailableRows.map((item) => `${escapeHtml(item.name)} (${escapeHtml(item.symbol)})`).join(', ')}. No usable live quote is currently available for these exchange tickers. They may be newly listed, suspended, delisted, or have an incorrect ticker mapping.</div>`
          : '';

        setStockDetailsMessage(
          `<div class="title">BSE Category: ${category} (${rows.length} stocks) <button type="button" title="Refresh live market details" onclick="loadBseCategoryDetails('${escapeHtml(category)}', true)" style="margin-left:8px;cursor:pointer;border:1px solid #2563eb;background:#2563eb;color:#fff;border-radius:6px;padding:5px 10px;font-weight:600">⟳ Refresh</button></div>` +
          `<table>` +
          `<thead><tr><th>Name</th><th>Date</th><th>Open</th><th>Close</th><th>High</th><th>Low</th><th>Volume</th><th>Change</th></tr></thead>` +
          `<tbody>${tableRows}</tbody>` +
          `</table>` +
          unavailableNote
        );

        const selectedBseCategory = document.getElementById('bseCategory')?.value || '';
        if (activeCategoryExchange !== 'bse' || selectedBseCategory !== category) return;

        categoryTableState.bse.category = category;
        categoryTableState.bse.rows = rows;
        categoryTableState.bse.sortKey = null;
        categoryTableState.bse.sortDirection = 'asc';
        renderCategoryTable('bse');
      } catch (error) {
        setStockDetailsMessage('Unable to load BSE category details right now.');
      }
    }

    async function loadNseCategoryDetails(category, forceRefresh=false) {
      setStockDetailsMessage('Loading NSE category stock details...');
      hideStockChart(); hideCompanyInfo();
      try {
        const refreshQuery = forceRefresh ? '&refresh=true' : '';
        const response = await fetch(`/api/nse-category-details?category=${encodeURIComponent(category)}${refreshQuery}`, {redirect:'follow'});
        if (response.redirected || response.status === 302) { window.location.href='/login'; return; }
        const data = await response.json();
        if (!response.ok || !data.success) {
          setStockDetailsMessage(data.message || 'Unable to load NSE category details.'); return;
        }
        const rows = Array.isArray(data.rows) ? data.rows : [];
        const tableRows = rows.map((item) => {
          const hasChange = item.change !== null && item.change !== undefined && !Number.isNaN(Number(item.change));
          const changeColor = hasChange && Number(item.change) >= 0 ? '#16836b' : '#dc2626';
          const changePrefix = hasChange && Number(item.change) >= 0 ? '+' : '';
          const volumeText = item.volume === null || item.volume === undefined ? '-' : Number(item.volume || 0).toLocaleString();
          const changeText = hasChange
            ? `${changePrefix}${formatNumber(item.change)} (${changePrefix}${formatNumber(item.change_percent)}%)`
            : '-';
          return `<tr><td>${item.name}</td><td>${item.latest_date}</td><td>${formatNumber(item.open_price)}</td><td>${formatNumber(item.close_price)}</td><td>${formatNumber(item.high_price)}</td><td>${formatNumber(item.low_price)}</td><td>${volumeText}</td><td style="color:${changeColor}">${changeText}</td></tr>`;
        }).join('');
        const unavailableRows = rows.filter((item) =>
          item.open_price === null && item.close_price === null && item.high_price === null && item.low_price === null && item.volume === null
        );
        const unavailableNote = unavailableRows.length
          ? `<div style="margin-top:10px;color:#7c2d12;font-size:12px"><strong>Note:</strong> Live details are unavailable for ${unavailableRows.map((item) => `${escapeHtml(item.name)} (${escapeHtml(item.symbol)})`).join(', ')}. No usable live quote is currently available for these exchange tickers. They may be newly listed, suspended, delisted, or have an incorrect ticker mapping.</div>`
          : '';
        categoryTableState.nse.category = category;
        categoryTableState.nse.rows = rows;
        categoryTableState.nse.sortKey = null;
        categoryTableState.nse.sortDirection = 'asc';
        renderCategoryTable('nse');

        const selectedNseCategory = document.getElementById('nseCategory')?.value || '';
        if (activeCategoryExchange !== 'nse' || selectedNseCategory !== category) return;
      } catch (error) {
        setStockDetailsMessage('Unable to load NSE category details right now.');
      }
    }

    async function loadStockHistory() {
      const symbol = getSelectedSymbol();
      const period = document.getElementById('chartRange').value;
      const interval = document.getElementById('chartInterval').value;
      const chartBox = document.getElementById('stockChartBox');
      const chartStatus = document.getElementById('stockChartStatus');
      const chartTitle = document.getElementById('stockChartTitle');

      if (!symbol) {
        hideStockChart();
        return;
      }

      chartBox.classList.remove('hidden');
      chartTitle.textContent = `${symbol} Price Chart`;
      chartStatus.textContent = 'Loading chart data...';
      try {
        const response = await fetch(`/api/stock-history?symbol=${encodeURIComponent(symbol)}&period=${encodeURIComponent(period)}&interval=${encodeURIComponent(interval)}`, {
          headers: {'Accept': 'application/json'},
          redirect: 'follow'
        });

        if (response.redirected || response.status === 302) {
          window.location.href = '/login';
          return;
        }

        const raw = await response.text();
        let data = null;
        try {
          data = JSON.parse(raw);
        } catch (parseError) {
          const trimmed = String(raw || '').trim().toLowerCase();
          if (trimmed.startsWith('<!doctype html') || trimmed.startsWith('<html')) {
            chartStatus.textContent = 'Session expired. Please log in again.';
          } else {
            chartStatus.textContent = 'Chart service returned an unexpected response.';
          }
          renderStockChart([]);
          return;
        }

        if (!response.ok || !data.success) {
          chartStatus.textContent = data.message || 'Unable to load chart data.';
          renderStockChart([]);
          return;
        }

        chartStatus.textContent = `Range: ${data.period} | Interval: ${data.interval} | Points: ${data.points.length}`;
        renderStockChart(data.points || []);
      } catch (error) {
        chartStatus.textContent = 'Unable to load chart data right now.';
        renderStockChart([]);
      }
    }

    async function loadStocks(country) {
      const select = document.getElementById('stockSymbol');
      const categorySelect = document.getElementById('bseCategory');
      const nseCategorySelect = document.getElementById('nseCategory');
      const bseRow = document.getElementById('bseRow');
      const nseRow = document.getElementById('nseRow');
      if (!select || !categorySelect || !nseCategorySelect || !bseRow || !nseRow) return;

      const prevValue = select.value;
      try {
        const response = await fetch(`/api/stocks?country=${encodeURIComponent(country)}`);
        const data = await response.json();

        if (!response.ok || !data.success || !Array.isArray(data.symbols)) {
          select.innerHTML = '<option value="">No stocks available</option>';
          bseRow.classList.add('hidden');
          nseRow.classList.add('hidden');
          return;
        }

        const sortedSymbols = data.symbols.map((item) => typeof item === 'string' ? {symbol:item,name:item} : item).sort((a,b) => String(a.name || a.symbol).localeCompare(String(b.name || b.symbol), undefined, {numeric:true,sensitivity:'base'}));
        select.innerHTML = '<option value="">Select Stock/ETF</option>' + sortedSymbols.map((item) => {
          const symbol = item.symbol;
          const name = item.name || item.symbol;
          return `<option value="${escapeHtml(symbol)}">${escapeHtml(name)} (${escapeHtml(symbol)})</option>`;
        }).join('');

        if (country === 'IN') {
          const bseCategories = (Array.isArray(data.bse_category_options) ? data.bse_category_options : []).slice().sort((a,b) => String(a).localeCompare(String(b), undefined, {sensitivity:'base'}));
          const nseCategories = (Array.isArray(data.nse_category_options) ? data.nse_category_options : []).slice().sort((a,b) => String(a).localeCompare(String(b), undefined, {sensitivity:'base'}));
          categorySelect.innerHTML = '<option value="">Select BSE Category</option>' + bseCategories.map((category) => `<option value="${escapeHtml(category)}">${escapeHtml(category)}</option>`).join('');
          nseCategorySelect.innerHTML = '<option value="">Select NSE Category</option>' + nseCategories.map((category) => `<option value="${escapeHtml(category)}">${escapeHtml(category)}</option>`).join('');
          bseRow.classList.remove('hidden');
          nseRow.classList.remove('hidden');
        } else {
          categorySelect.innerHTML = '<option value="">Select BSE Category</option>';
          nseCategorySelect.innerHTML = '<option value="">Select NSE Category</option>';
          bseRow.classList.add('hidden');
          nseRow.classList.add('hidden');
        }

        if (prevValue && Array.from(select.options).some((option) => option.value === prevValue)) {
          select.value = prevValue;
        }
        loadedStocksCountry = country;
      } catch (error) {
        select.innerHTML = '<option value="">Unable to load stocks</option>';
        bseRow.classList.add('hidden');
        nseRow.classList.add('hidden');
      }
    }

    function setCountry(country) {
      const countrySelect = document.getElementById('country');
      countrySelect.value = country;

      const isIndia = country === 'IN';
      const stockLabel = document.querySelector('.stock-row label[for="stockSymbol"]');
      stockLabel.textContent = `Stocks:`;

      const bseRow = document.getElementById('bseRow');
      const nseRow = document.getElementById('nseRow');
      const categorySelect = document.getElementById('bseCategory');
      const nseCategorySelect = document.getElementById('nseCategory');

      if (isIndia) {
        bseRow.classList.remove('hidden');
        nseRow.classList.remove('hidden');
        categorySelect.value = '';
        nseCategorySelect.value = '';
      } else {
        bseRow.classList.add('hidden');
        nseRow.classList.add('hidden');
        categorySelect.value = '';
        nseCategorySelect.value = '';
      }

      hideStockDetails();
      hideStockChart();
      hideCompanyInfo();
      loadStocks(country);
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

    function initDashboard() {
      window.onload = null;
      refreshDashboardStatus();
      setInterval(refreshDashboardStatus, 10000);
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

    function categorySortValue(item, key) {
      if (key === 'name') return String(item.name || '').trim().toLowerCase();
      if (key === 'date') return String(item.latest_date || '').trim();
      if (key === 'open') return item.open_price;
      if (key === 'close') return item.close_price;
      if (key === 'high') return item.high_price;
      if (key === 'low') return item.low_price;
      if (key === 'volume') return item.volume;
      if (key === 'change') return item.change;
      return '';
    }

    function sortCategoryTable(exchange, key) {
      const state = categoryTableState[exchange];
      if (!state || !state.rows.length) return;
      if (state.sortKey === key) {
        state.sortDirection = state.sortDirection === 'asc' ? 'desc' : 'asc';
      } else {
        state.sortKey = key;
        state.sortDirection = 'asc';
      }
      renderCategoryTable(exchange);
    }

    function renderCategoryTable(exchange) {
      const state = categoryTableState[exchange];
      if (!state) return;

      const sortedRows = [...state.rows].sort((a, b) => {
        if (!state.sortKey) return 0;
        const av = categorySortValue(a, state.sortKey);
        const bv = categorySortValue(b, state.sortKey);
        const aMissing = av === null || av === undefined || av === '';
        const bMissing = bv === null || bv === undefined || bv === '';
        if (aMissing && bMissing) return 0;
        if (aMissing) return 1;
        if (bMissing) return -1;

        let comparison = 0;
        if (['open', 'close', 'high', 'low', 'volume', 'change'].includes(state.sortKey)) {
          comparison = Number(av) - Number(bv);
        } else if (state.sortKey === 'date') {
          comparison = String(av).localeCompare(String(bv));
        } else {
          comparison = String(av).localeCompare(String(bv), undefined, {sensitivity: 'base', numeric: true});
        }
        return state.sortDirection === 'asc' ? comparison : -comparison;
      });

      const tableRows = sortedRows.map((item) => {
        const hasChange = item.change !== null && item.change !== undefined && !Number.isNaN(Number(item.change));
        const changeColor = hasChange && Number(item.change) >= 0 ? '#16836b' : '#dc2626';
        const changePrefix = hasChange && Number(item.change) >= 0 ? '+' : '';
        const volumeText = item.volume === null || item.volume === undefined ? '-' : Number(item.volume || 0).toLocaleString();
        const changeText = hasChange
          ? `${changePrefix}${formatNumber(item.change)} (${changePrefix}${formatNumber(item.change_percent)}%)`
          : '-';
        return `<tr><td>${escapeHtml(item.name)}</td><td>${escapeHtml(item.latest_date)}</td><td>${formatNumber(item.open_price)}</td><td>${formatNumber(item.close_price)}</td><td>${formatNumber(item.high_price)}</td><td>${formatNumber(item.low_price)}</td><td>${volumeText}</td><td style="color:${changeColor}">${changeText}</td></tr>`;
      }).join('');

      const headers = [
        ['name', 'Name'], ['date', 'Date'], ['open', 'Open'], ['close', 'Close'],
        ['high', 'High'], ['low', 'Low'], ['volume', 'Volume'], ['change', 'Change']
      ];
      const headerHtml = headers.map(([key, label]) => {
        const arrow = state.sortKey === key ? (state.sortDirection === 'asc' ? ' ▲' : ' ▼') : ' ↕';
        return `<th><button type="button" title="Sort by ${label}" onclick="sortCategoryTable('${exchange}', '${key}')" style="border:0;background:transparent;color:inherit;font-weight:700;padding:4px;cursor:pointer;white-space:nowrap">${label}${arrow}</button></th>`;
      }).join('');

      const unavailableRows = state.rows.filter((item) =>
        item.open_price === null && item.close_price === null && item.high_price === null && item.low_price === null && item.volume === null
      );
      const unavailableNote = unavailableRows.length
        ? `<div style="margin-top:10px;color:#7c2d12;font-size:12px"><strong>Note:</strong> Live details are unavailable for ${unavailableRows.map((item) => `${escapeHtml(item.name)} (${escapeHtml(item.symbol)})`).join(', ')}. No usable live quote is currently available for these exchange tickers. They may be newly listed, suspended, delisted, or have an incorrect ticker mapping.</div>`
        : '';

      const exchangeName = exchange.toUpperCase();
      const refreshFunction = exchange === 'bse' ? 'loadBseCategoryDetails' : 'loadNseCategoryDetails';
      setStockDetailsMessage(
        `<div class="title">${exchangeName} Category: ${escapeHtml(state.category)} (${state.rows.length} stocks) <button type="button" title="Refresh live market details" onclick="${refreshFunction}('${escapeHtml(state.category)}', true)"
        style="margin-left:8px;cursor:pointer;border:1px solid #2563eb;background:#2563eb;color:#fff;border-radius:6px;padding:5px 10px;font-weight:600">⟳ Refresh</button></div>` +
        `<table><thead><tr>${headerHtml}</tr></thead><tbody>${tableRows}</tbody></table>` +
        unavailableNote
      );
    }

    async function loadSelectedStock() {
      const symbol = getSelectedSymbol();
      if (!symbol) {
        hideStockDetails(); hideStockChart(); hideCompanyInfo(); return;
      }
      setStockDetailsMessage('Loading stock details...');
      try {
        const response = await fetch(`/api/stock-details?symbol=${encodeURIComponent(symbol)}`, {
          headers: {'Accept': 'application/json'}, redirect: 'follow'
        });
        if (response.redirected || response.status === 302) {
          window.location.href = '/login'; return;
        }
        const data = await response.json();
        if (!response.ok || !data.success) {
          setStockDetailsMessage(`<div class="title">${escapeHtml(symbol)}</div><div>${escapeHtml(data.message || 'Unable to load stock details.')}</div><button type="button" title="Refresh stock details" onclick="loadSelectedStock()" style="margin-top:10px;cursor:pointer;border:1px solid #2563eb;background:#2563eb;color:#fff;border-radius:6px;padding:5px 10px;font-weight:600">⟳ Refresh</button>`);
          hideStockChart(); hideCompanyInfo(); return;
        }
        const hasChange = data.change !== null && data.change !== undefined && !Number.isNaN(Number(data.change));
        const changeColor = hasChange && Number(data.change) >= 0 ? '#16836b' : '#dc2626';
        const changePrefix = hasChange && Number(data.change) >= 0 ? '+' : '';
        const changeText = hasChange ? `${changePrefix}${formatNumber(data.change)} (${changePrefix}${formatNumber(data.change_percent)}%)` : '-';
        setStockDetailsMessage(
          `<div class="title">${escapeHtml(data.name || data.symbol)} (${escapeHtml(data.symbol)}) <button type="button" title="Refresh stock details" onclick="loadSelectedStock()" style="margin-left:8px;cursor:pointer;border:1px solid #2563eb;background:#2563eb;color:#fff;border-radius:6px;padding:5px 10px;font-weight:600">⟳ Refresh</button></div>` +
          `<table><thead><tr><th>Name</th><th>Type</th><th>Date</th><th>Open</th><th>Close</th><th>High</th><th>Low</th><th>Volume</th><th>Change</th></tr></thead>` +
          `<tbody><tr><td>${escapeHtml(data.name || data.symbol)}</td><td>${escapeHtml(data.instrument_type || 'Stock')}</td>` +
          `<td>${escapeHtml(data.latest_date)}</td><td>${formatNumber(data.open_price)}</td><td>${formatNumber(data.close_price)}</td>` +
          `<td>${formatNumber(data.high_price)}</td><td>${formatNumber(data.low_price)}</td>` +
          `<td>${data.volume === null || data.volume === undefined ? '-' : Number(data.volume).toLocaleString()}</td>` +
          `<td style="color:${changeColor}">${changeText}</td></tr></tbody></table>`
        );
        await loadStockHistory();
        await loadCompanyInfo(symbol);
      } catch (error) {
        setStockDetailsMessage('Unable to load stock details right now.');
        hideStockChart(); hideCompanyInfo();
      }
    }
  </script>
</body>
</html>

'''
