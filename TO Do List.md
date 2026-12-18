# My Trade Notify — Future Features TO DO List

Use this list as a checklist and implement one step at a time.

## Required workflow for every code change

1. Before editing code, run the pre-live checklist using the project's `.venv` Python: `./.venv/bin/python check_list.py "Feature name"`. Record any existing failures and investigate them before coding; do not start feature work while the baseline is blocked.
2. Implement the change only after the baseline checklist passes.
3. After coding, rerun the checklist, including its unit, regression, route/authentication smoke, syntax, country, and live-data checks. Run any additional feature-specific unit or smoke checks needed for the change.
4. If any existing feature or check regresses, fix the change and rerun the affected checks and full checklist. Do not call the change complete until the checks pass; report environment or provider limitations clearly.

Use `./.venv/bin/python` so project dependencies are available. Use `--skip-live-data` only when the live-data check cannot be run, and state that limitation.

## Mandatory pre-live release gate

Before any new dashboard feature is opened live, use `check_list.py`:

```python
from check_list import run_pre_live_feature_check

run_pre_live_feature_check(
    "Your feature name",
    extra_checks=[your_feature_check],
    live_check=your_browser_or_api_smoke_check,
)
```

The checklist verifies Python syntax, dashboard JavaScript syntax, unittest discovery, country registry adapters, and Stock/ETF UI helpers. If any gate fails, startup or release is blocked.

Run manually:

```bash
python check_list.py "Feature name"
```

The PRIMARY pre-live gate verifies that every existing dashboard route, UI control, critical JavaScript function, country adapter, login flow, and protected-route redirect remains working. It also runs the complete unittest regression suite before live smoke validation. If any existing feature is impacted or any gate fails, startup or release is blocked and the new feature code must be revised.

### Live-data and Yahoo Finance gates (added after empty market panels)

Passing route/UI/unit checks does not prove panels show data. These gates close that gap:

- **Market panel saved-data fallback** (runs at every startup): every market panel route must go through `market_panels.get_panel`, every panel script must show the saved-data notice, and the checklist drives each route through live data, a simulated Yahoo outage with saved data, and an outage with nothing saved.
- **Yahoo load guards** (runs at every startup): panel services must keep their rate-limit back-off, and every `run_daily_*` updater must call `updated_today` so a service restart does not re-run it and flood Yahoo.
- **Live market data and service health** (command line only, so a Yahoo outage cannot block startup): `python check_list.py "Feature name"` also confirms every panel returns data for US, India and Canada, and fails if the service log shows more than 100 Yahoo crumb/rate-limit errors in the last 10 minutes. Use `--skip-live-data` only when offline.

Rules for new features:

- Any new market panel must be added to `PANEL_ROUTES` in `check_list.py`, `market_panels.PANELS` and the panel route/script pattern (`get_panel`, `marketStaleNote(data)`).
- Any new daily updater (`run_daily_*`) must call `updated_today` before its first run.
- Avoid restarting the dashboard repeatedly; each restart makes live Yahoo requests.

All additions must preserve existing functionality. The checklist is not a substitute for feature-specific tests, but no feature may reach live status until the regression inventory, full unit suite, authentication smoke, syntax checks, and all country checks pass.

## 1. Watchlist and portfolio — Completed

- [x] Add personal watchlists for Stocks and ETFs.
- [x] Track holdings, average cost, quantity, unrealized gain/loss, and portfolio allocation.
- [x] Add buy/sell and dividend events.
- [x] Support country-specific watchlists and portfolios for the US, India, and Canada.
- [x] Account-scope saved watchlist, transaction, and portfolio data.

## 2. Search and filtering

- [x] Search by ticker or company name.
- [x] Filter by exchange, sector, market capitalization, and price movement.
- [x] Sort by gain, loss, volume, volatility, and 30-day performance.

## 3. Alert preferences — Implementation order

1. [x] Percentage-move alerts.
2. [x] Volume-spike alerts.
3. [x] 30-day breakout alerts.
4. [x] 52-week high/low alerts.
5. [x] RSI alerts.
6. [x] Custom price-target alerts.
7. [x] Separate Stock and ETF alert rules.
8. [x] Quiet hours and email frequency settings.
9. [x] Once-per-day alert limits.

## 4. Better charting

- [x] Add candlestick charts.
- [x] Add 1D, 1W, 1M, 3M, 6M, 1Y, and 5Y ranges.
- [x] Overlay moving averages.
- [x] Overlay volume and VWAP.
- [x] Add Bollinger Bands and RSI.
- [x] Compare instruments with their country index.

## 5. Market overview

- [x] Show index movements.
- [x] Show advances versus declines.
- [x] Show market volatility.
- [x] Add top gainers and losers.
- [x] Add active-volume rankings.
- [x] Add open, pre-open, closed, and holiday market statuses.
- [x] Add sector heatmaps for the US, India, and Canada.

## 6. Fundamentals and valuation

- [x] Show market capitalization in the company info panel, formatted compactly in the reported currency.
- [x] Show trailing and forward P/E ratios and P/B in the company info panel.
- [x] Show dividend yield in the company info panel.
- [x] Show forward EPS growth estimate and revenue growth in the company info panel.
- [x] Show total debt and debt-to-equity leverage in the company info panel.
- [x] Add sector context and compare company fundamentals with leading industry peers and peer medians.
- [x] Show ETF expense ratio, assets under management, top holdings, and top-five concentration in the company info panel.

## 7. Reports and history

- [x] Add an opt-in personalized daily email digest with a user-selected timezone and delivery time.
- [x] Add opt-in weekly and monthly portfolio email summaries for prior-period activity and current holdings.
- [x] Save alert and notification history.
- [x] Add performance attribution by stock, ETF, sector, and country.
- [x] Add a selectable-range portfolio performance chart with country benchmark comparison.

## 8. Corporate actions

- [x] Show upcoming earnings-date windows and analyst EPS/revenue estimates on demand.
- [x] Show upcoming ex-dividend dates on demand for stocks and ETFs.
- [x] Show upcoming dividend-payment dates on demand for stocks and ETFs.
- [x] Show recent stock-split history on demand for stocks and ETFs.
- [x] Show recent SEC filings when available and official filing-search links for the US, Canada, and India.
- [x] Add an upcoming-events calendar for earnings and dividend dates across each country's watchlist and open portfolio holdings.

## 9. Reliability improvements

- [x] Add a scheduler and service health dashboard.
- [x] Show the last successful stock-update time.
- [x] Show the last successful ETF-update time.
- [x] Add API-failure monitoring.
- [x] Show stale-data warnings.
- [x] Show scheduled retry state for daily reports and live alerts, with consecutive failures, next retry time, last error, and service uptime.

## 10. Mobile and user experience

- [x] Make the dashboard adapt to phone, tablet, and desktop widths, with contained horizontal scrolling for dense data tables.
- [x] Add a browser-persisted light/dark theme toggle with dark styles for dashboard panels, forms, and tables.
- [x] Add account-scoped favorites and recently viewed Stocks/ETFs, with country-aware quick selection.
- [x] Open a prefilled custom price-target alert directly for a favorited Stock or ETF.
- [x] Save selected country and dashboard filters per account in the browser.

## 11. Code modularity and maintainability

- [x] Keep Python modules within approximately 1,000 lines.
- [x] Split dashboard routes into focused route modules.
- [x] Split storage for watchlist, portfolio, and percentage alerts.
- [x] Split live schedulers and alert monitoring into service modules.
- [x] Move feature-specific JavaScript and CSS out of oversized template modules.
- [x] Run the pre-live checklist for the completed modularity and dashboard enhancements (continue before future changes).
- [x] Verify all route contracts and the full unit suite.
- [x] Verify US, India, and Canada stock/ETF loading and partial-name search.
- [x] Verify watchlist add/remove, portfolio transaction add/remove, and percentage-alert add/remove.
- [x] Verify service status, started-at display, chart/company-info handlers, and stale country ETF-response protection.
- [ ] Restart and browser-smoke every changed flow before declaring it live.

## 12. Competitive feature backlog — next improvements

Prioritized from a comparison with TradingView, Koyfin, and Sharesight. Work through one item at a time using the required checklist above.

- [x] Improve portfolio return accuracy with cash-flow-adjusted total returns, dividend-aware benchmarks, and selectable base-currency conversion.
- [x] Add company and watchlist news feeds with filters for symbol, sector, and country.
- [ ] Expand the events calendar with economic releases such as central-bank decisions, inflation, employment, and GDP.
- [ ] Add saved fundamental screens with reusable combinations of valuation, growth, and financial-health filters.
- [ ] Add in-dashboard/browser notifications and consider mobile push or webhook delivery; include news and filing alerts.
- [ ] Add multi-year financial statement history and analyst estimate-revision tracking.
- [ ] Expand charting with drawing tools, historical replay, and strategy backtesting.
- [ ] Add portfolio transaction-file import; evaluate broker connections, tax reports, and additional asset classes as separate follow-up work.
- [ ] Add customizable dashboard layouts and reusable chart/table views.

## Recommended implementation order

- [x] 1. Watchlist
- [x] 2. Portfolio tracker
- [x] 3. Custom alert rules
- [x] 4. Search and advanced filtering
- [x] 5. Improved charting
- [x] 6. Market overview and sector heatmaps
- [x] 7. Fundamentals and valuation
- [x] 8. Corporate actions and events calendar
- [x] 9. Reports and historical summaries
- [x] 10. Reliability health dashboard
- [x] 11. Mobile and theme improvements

## Suggested first implementation — Completed

Create a working Watchlist feature covering:

- [x] Stock watchlists
- [x] ETF watchlists
- [x] Country-specific watchlists
- [x] Add/remove instruments
- [x] Email alerts for watchlist instruments
- [x] Daily watchlist digest with 5–10 selected instruments

- [x] Add direct chart fallback for US, India, and Canada when yfinance returns provider errors.
