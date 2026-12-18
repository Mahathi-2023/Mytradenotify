const DASHBOARD_THEME_STORAGE_KEY = 'mytradenotify-theme';

function applyDashboardTheme(theme, persist = false) {
  const selectedTheme = theme === 'dark' ? 'dark' : 'light';
  const root = document.documentElement;
  root.dataset.theme = selectedTheme;
  root.style.colorScheme = selectedTheme;
  const button = document.getElementById('themeToggleButton');
  if (button) {
    const dark = selectedTheme === 'dark';
    button.textContent = dark ? 'Light theme' : 'Dark theme';
    button.setAttribute('aria-label', `Switch to ${dark ? 'light' : 'dark'} theme`);
    button.setAttribute('aria-pressed', String(dark));
  }
  if (persist) {
    try { window.localStorage.setItem(DASHBOARD_THEME_STORAGE_KEY, selectedTheme); } catch (error) { /* Storage may be unavailable. */ }
  }
  return selectedTheme;
}

function initDashboardTheme() {
  let savedTheme = 'light';
  try {
    savedTheme = window.localStorage.getItem(DASHBOARD_THEME_STORAGE_KEY) || 'light';
  } catch (error) {
    savedTheme = 'light';
  }
  applyDashboardTheme(savedTheme);
  const button = document.getElementById('themeToggleButton');
  if (button) {
    button.addEventListener('click', () => {
      const currentTheme = document.documentElement.dataset.theme || 'light';
      applyDashboardTheme(currentTheme === 'dark' ? 'light' : 'dark', true);
    });
  }
}

// Apply the saved theme as soon as this head script runs to avoid a light-theme flash.
try {
  applyDashboardTheme(window.localStorage.getItem(DASHBOARD_THEME_STORAGE_KEY) || 'light');
} catch (error) {
  applyDashboardTheme('light');
}
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', initDashboardTheme, { once: true });
} else {
  initDashboardTheme();
}
