const dashboardPreferenceControls = [
  'chartRange', 'chartInterval', 'chartType', 'chartSma20', 'chartSma50', 'chartSma200',
  'chartVolume', 'chartVwap', 'chartBollinger', 'chartRsi', 'chartCountryIndex',
  'instrumentExchangeFilter', 'instrumentSectorFilter', 'instrumentMarketCapFilter',
  'instrumentMovementFilter', 'instrumentSortFilter', 'percentageAlertFilter',
  'volumeAlertFilter', 'breakoutAlertFilter', 'yearWeekAlertFilter', 'rsiAlertFilter',
  'customPriceAlertFilter',
];

function dashboardPreferencesStorageKey() {
  const accountKey = document.querySelector('main')?.dataset.accountPreferenceKey || 'default';
  return `mytradenotify:dashboard-preferences:${accountKey}`;
}

function readDashboardPreferences() {
  try {
    const value = JSON.parse(localStorage.getItem(dashboardPreferencesStorageKey()) || '{}');
    return value && typeof value === 'object' ? value : {};
  } catch (error) {
    return {};
  }
}

function saveDashboardPreferences() {
  try {
    const preferences = {country: document.getElementById('country')?.value || 'US', filters: {}};
    dashboardPreferenceControls.forEach(id => {
      const control = document.getElementById(id);
      if (!control) return;
      preferences.filters[id] = control.type === 'checkbox' ? control.checked : control.value;
    });
    localStorage.setItem(dashboardPreferencesStorageKey(), JSON.stringify(preferences));
  } catch (error) {
    // Keep the dashboard usable if browser storage is disabled or full.
  }
}

function initDashboardPreferences() {
  const preferences = readDashboardPreferences();
  const country = document.getElementById('country');
  const supportedCountries = Array.from(country?.options || []).map(option => option.value);
  if (country && supportedCountries.includes(preferences.country)) country.value = preferences.country;

  dashboardPreferenceControls.forEach(id => {
    const control = document.getElementById(id);
    const value = preferences.filters?.[id];
    if (!control || value === undefined) return;
    if (control.type === 'checkbox') control.checked = Boolean(value);
    else if (Array.from(control.options).some(option => option.value === String(value))) control.value = String(value);
  });

  document.getElementById('country')?.addEventListener('change', saveDashboardPreferences);
  dashboardPreferenceControls.forEach(id => document.getElementById(id)?.addEventListener('change', saveDashboardPreferences));
  saveDashboardPreferences();
  return country?.value || 'US';
}
