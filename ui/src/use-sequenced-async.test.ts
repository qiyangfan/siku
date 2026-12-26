import { renderHook } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { useSequencedAsync } from "./use-sequenced-async";
describe("useSequencedAsync", () => {
  it("begin 领取递增序号", () => {
    const { result } = renderHook(() => useSequencedAsync());
    expect(result.current.begin()).toBe(1);
    expect(result.current.begin()).toBe(2);
    expect(result.current.begin()).toBe(3);
  });

  it("isCurrent 只认最新序号，慢响应被作废", () => {
    const { result } = renderHook(() => useSequencedAsync());
    const slow = result.current.begin();
    expect(result.current.isCurrent(slow)).toBe(true);
    const fresh = result.current.begin();
    expect(result.current.isCurrent(slow)).toBe(false);
    expect(result.current.isCurrent(fresh)).toBe(true);
  });

  it("invalidate 令所有在途序号失效", () => {
    const { result } = renderHook(() => useSequencedAsync());
    const seq = result.current.begin();
    result.current.invalidate();
    expect(result.current.isCurrent(seq)).toBe(false);
  });
});
