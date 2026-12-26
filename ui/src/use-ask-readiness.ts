import { useCallback, useEffect, useRef, useState } from "react";
import { getSettings, normalizeReadiness, type AskReadiness } from "./api";

/**
 * 空态就绪提示的单次取数源：挂载时拉取 /api/settings，
 * 经 normalizeReadiness 严校验后落盘；失败静默置 null（提示省略，不阻塞主行动）。
 * App 问答门控另有跨视图刷新的单源（App.tsx refreshReadiness），两者共用同一解析层。
 */
export function useAskReadiness(): AskReadiness | null {
  const [readiness, setReadiness] = useState<AskReadiness | null>(null);
  const mountedRef = useRef(true);

  const load = useCallback(async () => {
    try {
      const settings = await getSettings();
      if (!mountedRef.current) {
        return;
      }
      setReadiness(normalizeReadiness(settings.ask_readiness));
    } catch {
      if (mountedRef.current) {
        setReadiness(null);
      }
    }
  }, []);

  useEffect(() => {
    mountedRef.current = true;
    // 取数落到异步续体：effect 体内不直接触发 setState，避免提交阶段级联渲染
    void Promise.resolve().then(load);
    return () => {
      mountedRef.current = false;
    };
  }, [load]);

  return readiness;
}
