const test = require("node:test");
const assert = require("node:assert/strict");
const { availableExchanges, filterSignals } = require("./signal-filters.js");

const signals = [
  { id: "1", exchange: "Binance", status: "WAITING" },
  { id: "2", exchange: "Bybit", status: "ENTRY_HIT" },
  { id: "3", exchange: "Binance", status: "STOP_LOSS" },
  { id: "4", exchange: "OKX", status: "TARGETS_COMPLETE" },
  { id: "5", exchange: "Bybit", status: "TARGET_HIT" }
];

test("exchange list is unique, sorted and ignores missing values", () => {
  assert.deepEqual(availableExchanges([...signals, {}, { exchange: " " }]), ["Binance", "Bybit", "OKX"]);
});

test("active status filter excludes terminal signals", () => {
  assert.deepEqual(filterSignals(signals, "active").map(x => x.id), ["1", "2", "5"]);
});

test("closed status filter includes terminal signals", () => {
  assert.deepEqual(filterSignals(signals, "closed").map(x => x.id), ["3", "4"]);
});

test("exchange and status filters combine correctly", () => {
  assert.deepEqual(filterSignals(signals, "all", "Binance").map(x => x.id), ["1", "3"]);
  assert.deepEqual(filterSignals(signals, "active", "Bybit").map(x => x.id), ["2", "5"]);
});

test("unknown exchange returns no signals and invalid input is safe", () => {
  assert.deepEqual(filterSignals(signals, "all", "Unknown"), []);
  assert.deepEqual(filterSignals(null), []);
  assert.deepEqual(availableExchanges(null), []);
});

test("all status filter keeps all matching exchange signals", () => {
  assert.deepEqual(filterSignals(signals, "all").map(x => x.id), ["1", "2", "3", "4", "5"]);
});
