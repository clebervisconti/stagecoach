/** Goal progress sparkline helpers for the Trends goals panel (issue #65). */

function goalRange(values: number[], target: number): { lo: number; hi: number } {
  const all = [...values, target];
  const lo = Math.min(...all);
  const hi = Math.max(...all);
  return lo === hi ? { lo: lo - 1, hi: hi + 1 } : { lo, hi };
}

/** Sparkline of a goal's values across finished rehearsals, oldest first. */
export function goalSparkline(values: number[], target?: number): string {
  if (values.length === 0) return "";
  const { lo, hi } = goalRange(values, target ?? values[0]);
  const step = values.length > 1 ? 120 / (values.length - 1) : 0;
  return values
    .map((value, index) => {
      const y = 22 - ((value - lo) / (hi - lo)) * 20;
      return `${index === 0 ? "M" : "L"}${(index * step).toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");
}

export function goalTargetY(values: number[], target: number): string {
  const { lo, hi } = goalRange(values, target);
  return (22 - ((target - lo) / (hi - lo)) * 20).toFixed(1);
}
