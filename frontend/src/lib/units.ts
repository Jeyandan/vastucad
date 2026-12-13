import { LengthUnit } from "../types/geometry";

export function toMm(val: number, unit: LengthUnit): number {
  switch (unit) {
    case "mm":
      return val;
    case "m":
      return val * 1000;
    case "ft":
      return val * 304.8;
    case "in":
      return val * 25.4;
  }
}

export function fromMm(mm: number, unit: LengthUnit): number {
  switch (unit) {
    case "mm":
      return mm;
    case "m":
      return mm / 1000;
    case "ft":
      return mm / 304.8;
    case "in":
      return mm / 25.4;
  }
}

export function formatLength(mm: number, unit: LengthUnit): string {
  const v = fromMm(mm, unit);
  if (unit === "mm") return `${Math.round(v)} mm`;
  if (unit === "m") return `${v.toFixed(2)} m`;
  if (unit === "ft") return `${v.toFixed(2)} ft`;
  return `${v.toFixed(1)} in`;
}

export function polygonAreaSqm(pts: { x: number; y: number }[]): number {
  if (pts.length < 3) return 0;
  let area = 0;
  for (let i = 0; i < pts.length; i++) {
    const j = (i + 1) % pts.length;
    area += pts[i].x * pts[j].y - pts[j].x * pts[i].y;
  }
  return Math.abs(area / 2) / 1_000_000;
}

export function sqmToSqft(sqm: number): number {
  return sqm / 0.09290304;
}

export function sqmToCents(sqm: number): number {
  return sqm / 40.468564224;
}
