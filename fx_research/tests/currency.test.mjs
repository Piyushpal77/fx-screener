import test from "node:test";
import assert from "node:assert/strict";
import { splitCalls } from "../web/currency.ts";

const calls = [
  { symbol: "EURUSD", side: 1, stress: 0.1 },
  { symbol: "USDJPY", side: -1, stress: 0.03 },
  { symbol: "GBPUSD", side: -1, stress: 0 },
  { symbol: "EURCHF", side: -1, stress: -0.02 },
];
test("base and quote directions, repeated calls and cancellations", () => {
  const rows = splitCalls(calls, false);
  const usd = rows.find((r) => r.code === "USD");
  assert.deepEqual(usd.short, [calls[0], calls[1]]);
  assert.deepEqual(usd.long, [calls[2]]);
  assert.equal(usd.balance, -1);
  assert.equal(usd.repeated, true);
  const eur = rows.find((r) => r.code === "EUR");
  assert.equal(eur.balance, 0);
  assert.equal(eur.repeated, false);
  assert.equal(
    rows.reduce((sum, r) => sum + r.balance, 0),
    0,
  );
});
test("strict double-cost filter and ordering", () => {
  assert.deepEqual(
    splitCalls(calls, true).map((r) => [r.code, r.balance]),
    [
      ["USD", -2],
      ["EUR", 1],
      ["JPY", 1],
    ],
  );
  assert.deepEqual(splitCalls(calls.slice(2), true), []);
});
test("empty and abstaining calls add no currency legs", () => {
  assert.deepEqual(splitCalls([], false), []);
  assert.deepEqual(
    splitCalls([{ symbol: "USDJPY", side: 0, stress: 1 }], false),
    [],
  );
});
