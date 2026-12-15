# My Trade Notify Coding Instructions

## Release gate
- Run `python check_list.py "Feature name"` and pass every check before adding or opening a dashboard feature live.
- Run the full unittest suite and browser smoke tests for the changed country flows.
- Preserve US, India, and Canada behavior, account scoping, authentication, and existing routes.

## Module size and maintainability
- Do not add large features directly to oversized modules.
- Target each Python module at under approximately 1,000 lines.
- Split by responsibility: storage, Flask routes, schedulers, email/market data, and browser UI helpers.
- Prefer focused modules such as `*_store.py`, `*_routes.py`, `*_service.py`, and country-specific adapters.
- Keep `MSH100005.py`, `MSH100008.py`, and `MSH100007.py` as integration points, not feature implementations.
- Extract repeated browser JavaScript or percentage-alert UI code into a dedicated static JS module when it grows.
- Do not leave duplicate implementations of the same alert, watchlist, portfolio, or market behavior.
- If a module is already oversized, extract the smallest coherent feature unit before making related changes.

## Full dashboard regression discipline
- Before every live enhancement, run `python check_list.py "Feature name"` and require every check to pass.
- Verify all 20 dashboard route contracts, US/India/Canada stock and ETF loading, partial-name search, watchlist add/remove, portfolio transaction add/remove, percentage-alert add/remove, service status and started-at display, chart and company-info handlers, and stale country ETF-response protection.
- Run the full unittest suite and browser smoke tests; do not rely only on route presence or syntax checks.
- Passing the checklist is not proof that panels show data: confirm live data for US, India, and Canada (`python check_list.py` runs a live market-data check and a service-log check; do not skip them unless offline).
- Every market panel must use `market_panels.get_panel` (saved-data fallback) and show `marketStaleNote(data)`; register new panels in `PANEL_ROUTES` in `check_list.py`.
- Yahoo Finance rate-limits easily: share downloads, back off with `yahoo_guard`, never loop per-symbol requests over large universes, and give every `run_daily_*` updater an `updated_today` guard so restarts do not re-run it.
- Do not restart the dashboard repeatedly; each restart and test run makes live Yahoo requests.
- Restart the dashboard and verify login plus every changed flow in the browser before declaring completion.

## Change discipline
- Read only the relevant module sections and symbols before editing.
- Add or update focused tests with every feature or refactor.
- Use atomic file writes and preserve existing runtime data/state files.
- Restart the dashboard after approved live changes and verify login plus the affected feature in the browser.
