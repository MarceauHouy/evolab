import { describe, expect, it } from "vitest";
import { componentIndices, flatIndex, meanCI, t95 } from "./stats";

describe("t95", () => {
  it("matches tables and the normal limit", () => {
    expect(t95(1)).toBeCloseTo(12.706, 3);
    expect(t95(10)).toBeCloseTo(2.228, 3);
    expect(t95(40)).toBeCloseTo(2.0211, 3);
    expect(t95(120)).toBeCloseTo(1.9799, 3);
    expect(t95(1e6)).toBeCloseTo(1.96, 3);
  });
});

describe("meanCI", () => {
  it("ignores NaN and computes the t interval", () => {
    const r = meanCI([1, 2, 3, NaN, 4]);
    expect(r.n).toBe(4);
    expect(r.mean).toBe(2.5);
    expect(r.hi - r.mean).toBeCloseTo(3.182 * Math.sqrt(5 / 3) / 2, 3);
  });
  it("handles degenerate inputs", () => {
    expect(meanCI([NaN]).n).toBe(0);
    expect(Number.isNaN(meanCI([2]).lo)).toBe(true);
  });
});

describe("component indices", () => {
  it("enumerates a selection in row-major order", () => {
    const ix = componentIndices([3, 2], ["all", 1]);
    expect(ix).toEqual([[0, 1], [1, 1], [2, 1]]);
    expect(ix.map((i) => flatIndex([3, 2], i))).toEqual([1, 3, 5]);
  });
});
