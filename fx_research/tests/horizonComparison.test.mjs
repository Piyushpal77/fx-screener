import test from "node:test";
import assert from "node:assert/strict";
import { compareHorizons, steps } from "../web/horizonComparison.ts";

function compare(values, recovered = []) {
  const rows = new Map();
  values.forEach((d, i) =>
    rows.set("EURUSD" + steps[i], {
      directions: { M11: d },
      reconstructed: recovered.includes(i),
    }),
  );
  return compareHorizons(rows, "EURUSD");
}
test("agreement needs two calls and no opposition", () => {
  for (const d of [-1, 1]) {
    assert.equal(compare([d, d, 0]).status, "Aligned");
    assert.equal(compare([d, d]).status, "Aligned");
    assert.equal(compare([d, d, -d]).status, "Conflict");
    assert.equal(compare([0, d, -d]).status, "Conflict");
    assert.equal(compare([0, d, 0]).status, "Single");
  }
});
test("reconstruction cannot create or reverse agreement", () => {
  const pair = compare([1, 1, -1], [2]);
  assert.equal(pair.status, "Aligned");
  assert.equal(pair.active, 2);
  assert.equal(pair.cells[2].direction, undefined);
  assert.equal(pair.cells[2].recovered, true);
  assert.equal(compare([1, 1, 0], [0]).status, "Single");
});
test("missing, invalid and skipped values remain distinct", () => {
  assert.equal(compare([0, 0, 0]).status, "All skip");
  assert.equal(compare([0, 0]).status, "Incomplete");
  assert.equal(compare([0, 0, 2]).status, "Incomplete");
  assert.equal(compare([]).active, 0);
});
