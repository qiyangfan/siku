import { useCallback, useMemo, useRef } from "react";

/** 序号守卫句柄：begin 领新序号，isCurrent 验活，invalidate 全量作废。 */
export type SequencedAsync = {
  begin: () => number;
  isCurrent: (seq: number) => boolean;
  invalidate: () => void;
};

/**
 * 异步操作独立序号守卫：慢响应不得覆盖新操作的结果，也避免 loading 旗标互相卡死。
 * 每组异步操作各自调用一次本 hook 取得独立序号流；发起前 begin() 领取序号，
 * 写状态前用 isCurrent(seq) 确认自己仍是最新请求。
 * 返回对象经 useMemo 稳定，可安全放入 useCallback/useEffect 依赖数组。
 */
export function useSequencedAsync(): SequencedAsync {
  const seqRef = useRef(0);
  // 领取新序号，同时令更早的序号全部失效
  const begin = useCallback(() => ++seqRef.current, []);
  const isCurrent = useCallback((seq: number) => seq === seqRef.current, []);
  // 主动作废：令所有在途序号失效（如返回列表时丢弃在途详情请求）
  const invalidate = useCallback(() => {
    seqRef.current += 1;
  }, []);
  return useMemo(
    () => ({ begin, isCurrent, invalidate }),
    [begin, isCurrent, invalidate],
  );
}
