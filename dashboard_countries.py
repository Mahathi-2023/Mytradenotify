"""Country registry and feature configuration for the trade dashboard."""

from dataclasses import dataclass, field
from importlib import import_module
from typing import Any, Iterable, Optional


@dataclass(frozen=True)
class CountryConfig:
    code: str
    name: str
    currency: str
    locale: str
    timezone: str
    exchanges: tuple[str, ...]
    universe_source: str
    features: frozenset[str] = field(default_factory=frozenset)
    regulatory_fields: tuple[str, ...] = ()


COUNTRIES: dict[str, CountryConfig] = {
    'IN': CountryConfig(
        code='IN', name='India', currency='INR', locale='en-IN', timezone='Asia/Kolkata',
        exchanges=('NSE', 'BSE'), universe_source='India.M1000005',
        features=frozenset({'stock_universe', 'exchange_categories', 'market_hours'}),
        regulatory_fields=('exchange', 'instrument_type'),
    ),
    'US': CountryConfig(
        code='US', name='United States', currency='USD', locale='en-US', timezone='America/New_York',
        exchanges=('NASDAQ', 'NYSE', 'NYSE American'), universe_source='US.M2000005',
        features=frozenset({'stock_universe', 'exchange_categories', 'market_hours'}),
        regulatory_fields=('exchange', 'instrument_type'),
    ),
    'CA': CountryConfig(
        code='CA', name='Canada', currency='CAD', locale='en-CA', timezone='America/Toronto',
        exchanges=('TSX', 'TSX Venture', 'CSE'), universe_source='Canada.M3000005',
        features=frozenset({'stock_universe', 'exchange_categories', 'market_hours'}),
        regulatory_fields=('exchange', 'instrument_type'),
    ),
}

_COUNTRY_MODULES = {
    'IN': {
        'market': 'India.M1000001', 'market_data': 'India.M1000002',
        'email': 'India.M1000003', 'universe': 'India.M1000005',
    },
    'US': {
        'market': 'US.M2000001', 'market_data': 'US.M2000002',
        'email': 'US.M2000003', 'universe': 'US.M2000005',
    },
    'CA': {
        'market': 'Canada.M3000001', 'market_data': 'Canada.M3000002',
        'email': 'Canada.M3000003', 'universe': 'Canada.M3000005',
    },
}


def normalize_country(country: Optional[str], default: str = 'US') -> str:
    code = str(country or default).strip().upper()
    return code if code in COUNTRIES else default


def get_country_config(country: Optional[str], default: str = 'US') -> CountryConfig:
    code = normalize_country(country, default)
    return COUNTRIES[code]


def country_options() -> list[dict[str, Any]]:
    return [
        {'code': config.code, 'name': config.name, 'currency': config.currency,
         'timezone': config.timezone, 'locale': config.locale,
         'exchanges': list(config.exchanges), 'features': sorted(config.features)}
        for config in COUNTRIES.values()
    ]


def feature_enabled(country: Optional[str], feature: str) -> bool:
    return feature in get_country_config(country).features


def validate_country_registry() -> list[str]:
    errors: list[str] = []
    for code, config in COUNTRIES.items():
        if not config.name:
            errors.append(f'{code}: name is required')
        if not config.currency:
            errors.append(f'{code}: currency is required')
        if not config.timezone:
            errors.append(f'{code}: timezone is required')
        if code not in _COUNTRY_MODULES:
            errors.append(f'{code}: adapter modules are missing')
    return errors


def get_country_adapter(country: Optional[str], default: str = 'US') -> dict[str, Any]:
    code = normalize_country(country, default)
    module_paths = _COUNTRY_MODULES[code]
    adapter: dict[str, Any] = {'config': COUNTRIES[code]}
    for role, module_path in module_paths.items():
        adapter[role] = import_module(module_path)
    return adapter


def get_country_market(country: Optional[str], default: str = 'US') -> Any:
    return get_country_adapter(country, default)['market']


def get_country_market_data(country: Optional[str], default: str = 'US') -> Any:
    return get_country_adapter(country, default)['market_data']


def get_country_report_module(country: Optional[str], default: str = 'US') -> Any:
    return get_country_adapter(country, default)['market']


def get_country_email_module(country: Optional[str], default: str = 'US') -> Any:
    return get_country_adapter(country, default)['email']


def get_country_universe_module(country: Optional[str], default: str = 'US') -> Any:
    return get_country_adapter(country, default)['universe']
