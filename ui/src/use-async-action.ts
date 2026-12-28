import { useCallback } from "react";
import { connectionFallback } from "./api";
import { useSequencedAsync } from "./use-sequenced-async";

/**
 * 异步动作模板：序号守卫 + loading 布尔 + 错误清理/写入的包裹层单点。
 * GraphView 等视图的「begin → setActive(true) → 清错 → try/验活 → 写结果 →
 * finally 复位」五段式经本 hook 收敛；带特殊错误分型的动作（如 wiki 的
 * 图谱缺失切换）保持手写，不强行套模板。
 */
export function useAsyncAction() {
  const seq = useSequencedAsync();
  const run = useCallback(
    async <T>(options: {
      /** 进行中旗标的写入器（如 setSearching）；进入置 true，仅最新序号负责复位。 */
      setActive: (active: boolean) => void;
      /** 进入动作时执行的错误/附注清理（如清 actionError 与 buildNote）。 */
      clearError?: () => void;
      /** 失败文案写入器；入参为 connectionFallback 归一后的用户可读文案。 */
      onError: (message: string) => void;
      operation: () => Promise<T>;
      /** 结果写入；仅在当前序号仍有效时调用。 */
      onResult?: (result: T) => void | Promise<void>;
    }): Promise<void> => {
      const current = seq.begin();
      options.setActive(true);
      options.clearError?.();
      try {
        const result = await options.operation();
        if (!seq.isCurrent(current)) {
          return;
        }
        await options.onResult?.(result);
      } catch (caught: unknown) {
        if (!seq.isCurrent(current)) {
          return;
        }
        options.onError(connectionFallback(caught));
      } finally {
        if (seq.isCurrent(current)) {
          options.setActive(false);
        }
      }
    },
    [seq],
  );
  return { run };
}
