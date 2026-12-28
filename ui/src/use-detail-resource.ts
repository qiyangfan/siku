import { useCallback, useState } from "react";
import { useSequencedAsync, type SequencedAsync } from "./use-sequenced-async";

/** 列表项 active-class 三元式的单点：active 时追加 ``-active`` 后缀类。 */
export function listItemClass(base: string, active: boolean): string {
  return active ? `${base} ${base}-active` : base;
}

/**
 * 详情资源打开/返回流程（F6）：浏览笔记与 wiki 条目共用同一模板——
 * 打开时领序号、置 loading、清旧错误，成功替换选中内容，失败清空旧内容再报错
 * （错误卡不得与上一篇正文同屏造成误读）；返回列表时序号作废并三连重置。
 * 只收敛流程，不收敛渲染：browse-meta 与 wiki-freshness 的业务含义各视图自持。
 *
 * @param fetcher 按资源标识取详情的 API 函数（getNote / getWikiEntry 等）
 * @param describeError 错误转文案（通常传 connectionFallback）
 */
export function useDetailResource<Id, T>(
  fetcher: (id: Id) => Promise<T>,
  describeError: (caught: unknown) => string,
): WikiDetailResource<Id, T> {
  const seq: SequencedAsync = useSequencedAsync();
  const [selected, setSelected] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const openDetail = useCallback(
    async (id: Id) => {
      const ticket = seq.begin();
      setLoading(true);
      setError(null);
      try {
        const detail = await fetcher(id);
        if (!seq.isCurrent(ticket)) {
          return;
        }
        setSelected(detail);
      } catch (caught: unknown) {
        if (!seq.isCurrent(ticket)) {
          return;
        }
        // 清掉旧内容：错误卡不得与上一篇正文同屏造成误读
        setSelected(null);
        setError(describeError(caught));
      } finally {
        if (seq.isCurrent(ticket)) {
          setLoading(false);
        }
      }
    },
    [seq, fetcher, describeError],
  );

  const reset = useCallback(() => {
    seq.invalidate();
    setSelected(null);
    setError(null);
    setLoading(false);
  }, [seq]);

  // 详情面板展开判定（loading/选中/错误三态）：Browse 与 Wiki 的同一派生式单点。
  const open = loading || selected !== null || error !== null;

  return {
    selected,
    error,
    loading,
    open,
    openDetail,
    reset,
  };
}

export type WikiDetailResource<Id, T> = {
  /** 当前选中的详情；失败或未选中时为 null */
  selected: T | null;
  /** 打开失败的文案（已含连接降级提示） */
  error: string | null;
  /** 是否正在取详情 */
  loading: boolean;
  /** 详情面板是否展开（loading/选中/错误任一即展开；双栏布局据此切换） */
  open: boolean;
  /** 打开详情（领序号 + loading + 清旧内容 + 守卫替换） */
  openDetail: (id: Id) => Promise<void>;
  /** 返回列表：作废在途请求并三连重置（选中/错误/loading） */
  reset: () => void;
};
