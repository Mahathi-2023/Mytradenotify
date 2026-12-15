"""Market-overview panels with a saved-data fallback: live data when available, otherwise the last good snapshot."""

import market_breadth_service as breadth
import market_movers_service as movers
import market_snapshot_store as snapshots
import market_volatility_service as volatility
import market_volume_service as active_volume
import sector_heatmap_service as sectors
from dashboard_countries import get_country_market


def _names(country):
    market = get_country_market(country)
    return lambda symbol: market.get_stock_name(symbol)


PANELS = {
    'breadth': lambda country: breadth.get_market_breadth(country),
    'volatility': lambda country: volatility.get_market_volatility(country),
    'movers': lambda country: movers.get_market_movers(country, name_lookup=_names(country)),
    'active_volume': lambda country: active_volume.get_active_volume(country, name_lookup=_names(country)),
    'sector_heatmap': lambda country: sectors.get_sector_heatmap(country),
}


def get_panel(name, country, panels=None, store=snapshots, now=None):
    """Return live panel data (and save it), else saved data marked stale, else None."""
    compute = (panels or PANELS)[name]
    try:
        data = compute(country)
    except Exception:
        data = None

    if data:
        if not data.get('loading') or data.get('sectors'):
            try:
                store.save(name, country, data, now=now)
            except Exception:
                pass
        return data

    try:
        saved = store.load(name, country, now=now)
    except Exception:
        saved = None
    if not saved:
        return None
    result = dict(saved['data'], stale=True, saved_at=saved['saved_at'])
    if 'loading' in result:
        result['loading'] = False
    return result
