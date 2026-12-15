# My Trade Notify — Future Features TO DO List

Use this list as a checklist and implement one step at a time.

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

- [ ] Show market capitalization.
- [ ] Show P/E and P/B ratios.
- [ ] Show dividend yield.
- [ ] Show EPS growth and revenue growth.
- [ ] Show debt and leverage levels.
- [ ] Add sector and peer comparisons.
- [ ] Show ETF expense ratio, assets under management, holdings, and concentration.

## 7. Reports and history

- [ ] Add a personalized daily email digest.
- [ ] Add weekly and monthly portfolio summaries.
- [ ] Save alert and notification history.
- [ ] Add performance attribution by stock, ETF, sector, and country.

## 8. Corporate actions

- [ ] Add earnings-announcement information.
- [ ] Add ex-dividend dates.
- [ ] Add dividend-payment dates.
- [ ] Add stock-split information.
- [ ] Add exchange filings.
- [ ] Add an upcoming-events calendar.

## 9. Reliability improvements

- [x] Add a scheduler and service health dashboard.
- [x] Show the last successful stock-update time.
- [x] Show the last successful ETF-update time.
- [x] Add API-failure monitoring.
- [x] Show stale-data warnings.
- [ ] Add retry status and service uptime.

## 10. Mobile and user experience

- [ ] Make the dashboard fully responsive for mobile.
- [ ] Add dark and light themes.
- [ ] Add favorites and recently viewed instruments.
- [ ] Save selected country and filters.

## 11. Code modularity and maintainability

- [ ] Keep Python modules within approximately 1,000 lines.
- [ ] Split dashboard routes into focused route modules.
- [ ] Split storage for watchlist, portfolio, and percentage alerts.
- [ ] Split live schedulers and alert monitoring into service modules.
- [ ] Move feature-specific JavaScript and CSS out of oversized template modules.
- [ ] Run the pre-live checklist before every modularity or dashboard enhancement change.
- [ ] Verify all route contracts and the full unit suite.
- [ ] Verify US, India, and Canada stock/ETF loading and partial-name search.
- [ ] Verify watchlist add/remove, portfolio transaction add/remove, and percentage-alert add/remove.
- [ ] Verify service status, started-at display, chart/company-info handlers, and stale country ETF-response protection.
- [ ] Restart and browser-smoke every changed flow before declaring it live.

## Recommended implementation order

- [x] 1. Watchlist
- [x] 2. Portfolio tracker
- [x] 3. Custom alert rules
- [ ] 4. Search and advanced filtering
- [ ] 5. Improved charting
- [ ] 6. Market overview and sector heatmaps
- [ ] 7. Fundamentals and valuation
- [ ] 8. Corporate actions and events calendar
- [ ] 9. Reports and historical summaries
- [ ] 10. Reliability health dashboard
- [ ] 11. Mobile and theme improvements

## Suggested first implementation — Completed

Create a working Watchlist feature covering:

- [x] Stock watchlists
- [x] ETF watchlists
- [x] Country-specific watchlists
- [x] Add/remove instruments
- [ ] Email alerts for watchlist instruments
- [ ] Daily watchlist digest with 5–10 selected instruments

- [x] Add direct chart fallback for US, India, and Canada when yfinance returns provider errors.
