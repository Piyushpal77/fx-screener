export const steps = [6, 12, 30];
type Forecast = { directions: Record<string, number>; reconstructed?: boolean };

export function compareHorizons(rows: Map<string, Forecast>, symbol: string) {
  const cells = steps.map((n) => {
    const row = rows.get(symbol + n);
    const d = row?.directions.M11;
    return {
      n,
      recovered: Boolean(row?.reconstructed),
      direction:
        !row?.reconstructed && (d === 1 || d === -1 || d === 0) ? d : undefined,
    };
  });
  const longs = cells.filter((c) => c.direction === 1).length;
  const shorts = cells.filter((c) => c.direction === -1).length;
  const active = longs + shorts;
  const status =
    longs && shorts
      ? "Conflict"
      : active >= 2
        ? "Aligned"
        : active === 1
          ? "Single"
          : cells.every((c) => c.direction === 0)
            ? "All skip"
            : "Incomplete";
  return { cells, status, active };
}
