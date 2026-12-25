import type { AskReadiness } from "./api";

// missing token 的中文说明；内核只出机器 token（App 问答门控与设置页无效警示共用）
const MISSING_LABELS: Record<string, string> = {
  "llm.api_key": "LLM 通道的 API key",
  "embedding.base_url": "embedding 通道的 base_url",
  "embedding.model": "embedding 通道的 model",
};

export function describeMissing(missing: string[]): string {
  const parts = missing.map((token) => MISSING_LABELS[token] ?? token);
  return `还差：${parts.join("、")}。`;
}

// invalid token 的中文话术；值来自 env/程序传入层，保存覆盖不了，指引必须指向真正来源。
export function invalidTokenText(token: string): string {
  if (token === "llm.protocol") {
    return (
      "LLM 通道的接口协议取值无效：该值来自优先级高于本页设置的环境变量或程序传入层" +
      "（如 SIKU_LLM_PROTOCOL），保存覆盖不了它；该通道在当前服务内不可用（问答/图谱" +
      "请求将报错），检索不受影响。请在启动服务的终端修正或取消该变量后重启服务。"
    );
  }
  if (token === "embedding.protocol") {
    return (
      "embedding 通道不支持接口协议字段：该值来自程序传入层，保存覆盖不了它；" +
      "请从启动服务的命令行或环境中移除该字段后重启服务。"
    );
  }
  return `模型通道存在无效配置（${token}）：请修正后重启服务。`;
}

// 问答门控卡的就绪概览（readiness 已过 normalizeReadiness，invalid 只可能来自类型层）
export function readinessHint(readiness: AskReadiness): string | null {
  const invalidTokens = readiness.invalid ?? [];
  if (invalidTokens.length > 0) {
    return invalidTokenText(invalidTokens[0] ?? "");
  }
  if (!readiness.ready && readiness.missing.length > 0) {
    return describeMissing(readiness.missing);
  }
  return null;
}
