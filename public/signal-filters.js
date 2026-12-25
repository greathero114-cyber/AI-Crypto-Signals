(function (root) {
  "use strict";

  function availableExchanges(signals) {
    if (!Array.isArray(signals)) return [];
    return [...new Set(signals
      .filter(signal => signal && typeof signal.exchange === "string" && signal.exchange.trim())
      .map(signal => signal.exchange.trim()))].sort((a, b) => a.localeCompare(b));
  }

  function filterSignals(signals, statusFilter = "active", exchangeFilter = "all") {
    if (!Array.isArray(signals)) return [];
    const terminal = new Set(["STOP_LOSS", "TARGETS_COMPLETE", "EXPIRED", "CANCELLED"]);
    return signals.filter(signal => {
      if (!signal || typeof signal !== "object") return false;
      if (exchangeFilter !== "all" && signal.exchange !== exchangeFilter) return false;
      if (statusFilter === "active") return !terminal.has(signal.status);
      if (statusFilter === "closed") return terminal.has(signal.status);
      return true;
    });
  }

  const api = Object.freeze({ availableExchanges, filterSignals });
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  if (root) root.AICryptoSignalFilters = api;
})(typeof globalThis !== "undefined" ? globalThis : this);
