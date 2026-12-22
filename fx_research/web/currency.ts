export type Call = { symbol: string; side: number; stress: number };
type Currency = { code: string; long: Call[]; short: Call[] };

export function splitCalls(calls: Call[], qualified: boolean) {
  const groups = new Map<string, Currency>();
  for (const call of calls) {
    if (qualified && !(call.stress > 0)) continue;
    const { symbol, side } = call;
    if (Math.abs(side) !== 1 || !/^[A-Z]{6}$/.test(symbol)) continue;
    for (const start of [0, 3]) {
      const code = symbol.slice(start, start + 3);
      const row: Currency = groups.get(code) ?? { code, long: [], short: [] };
      const direction = start === 0 ? side : -side;
      (direction > 0 ? row.long : row.short).push(call);
      groups.set(code, row);
    }
  }
  return [...groups.values()]
    .map((row) => ({
      ...row,
      balance: row.long.length - row.short.length,
      repeated: Math.max(row.long.length, row.short.length) >= 2,
    }))
    .sort(
      (a, b) =>
        Math.abs(b.balance) - Math.abs(a.balance) ||
        b.long.length + b.short.length - (a.long.length + a.short.length) ||
        a.code.localeCompare(b.code),
    );
}
