// Apply a saved override before the first paint. Otherwise CSS follows the device.
try {
  const theme = localStorage.getItem("trustlens.theme");
  if (theme === "light" || theme === "dark") {
    document.documentElement.dataset.theme = theme;
  }
} catch {
  // The device theme still works when storage is unavailable.
}
