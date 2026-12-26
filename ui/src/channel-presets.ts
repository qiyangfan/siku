import type { ChannelName, ChannelSettingsView } from "./api";

// LLM 线协议（ADR-0012）；空串 = 未显式设置（内核按 openai-chat 执行）
export const LLM_PROTOCOL_OPTIONS = [
  { value: "openai-chat", label: "OpenAI Chat 兼容（/chat/completions）" },
  { value: "anthropic", label: "Anthropic Messages 兼容（/v1/messages）" },
  { value: "openai-responses", label: "OpenAI Responses（/responses）" },
];

// 厂商预设（UI 层静态表）；api_key_env 为 null 表示本地端点无凭证。
export const OLLAMA_BASE_URL = "http://127.0.0.1:11434/v1";

export type VendorPreset = {
  id: string;
  label: string;
  base_url: string;
  model: string;
  api_key_env: string | null;
  // 该预设的线协议；null = 不适用（embedding/rerank 预设）或不改动
  protocol: string | null;
};

const LLM_PRESETS: VendorPreset[] = [
  {
    id: "dashscope",
    label: "通义千问（阿里云百炼）",
    base_url: "https://dashscope.aliyuncs.com/compatible-mode/v1",
    model: "qwen-max",
    api_key_env: "DASHSCOPE_API_KEY",
    protocol: "openai-chat",
  },
  {
    id: "dashscope-anthropic",
    label: "通义千问（Anthropic 分支）",
    base_url: "https://dashscope.aliyuncs.com/api/v2/apps/claude-code-proxy",
    model: "qwen3-max",
    api_key_env: "DASHSCOPE_API_KEY",
    protocol: "anthropic",
  },
  {
    id: "deepseek",
    label: "DeepSeek",
    base_url: "https://api.deepseek.com",
    model: "deepseek-chat",
    api_key_env: "DEEPSEEK_API_KEY",
    protocol: "openai-chat",
  },
  {
    id: "moonshot",
    label: "Kimi（月之暗面）",
    base_url: "https://api.moonshot.cn/v1",
    model: "kimi-k2-0905-preview",
    api_key_env: "MOONSHOT_API_KEY",
    protocol: "openai-chat",
  },
  {
    id: "moonshot-anthropic",
    label: "Kimi（Anthropic 分支）",
    base_url: "https://api.moonshot.cn/anthropic",
    model: "kimi-k2-0905-preview",
    api_key_env: "MOONSHOT_API_KEY",
    protocol: "anthropic",
  },
  {
    id: "zhipu",
    label: "智谱 GLM",
    base_url: "https://open.bigmodel.cn/api/paas/v4",
    model: "glm-4-plus",
    api_key_env: "ZHIPUAI_API_KEY",
    protocol: "openai-chat",
  },
  {
    id: "zhipu-anthropic",
    label: "智谱 GLM（Anthropic 分支）",
    base_url: "https://open.bigmodel.cn/api/anthropic",
    model: "glm-4-plus",
    api_key_env: "ZHIPUAI_API_KEY",
    protocol: "anthropic",
  },
  {
    id: "siliconflow",
    label: "硅基流动 SiliconFlow",
    base_url: "https://api.siliconflow.cn/v1",
    model: "deepseek-ai/DeepSeek-V3",
    api_key_env: "SILICONFLOW_API_KEY",
    protocol: "openai-chat",
  },
  {
    id: "volcengine-ark",
    label: "火山方舟（豆包）",
    base_url: "https://ark.cn-beijing.volces.com/api/v3",
    model: "doubao-seed-1.6",
    api_key_env: "ARK_API_KEY",
    protocol: "openai-chat",
  },
  {
    id: "qianfan",
    label: "百度千帆",
    base_url: "https://qianfan.baidubce.com/v2",
    model: "ernie-4.5-turbo-128k",
    api_key_env: "QIANFAN_API_KEY",
    protocol: "openai-chat",
  },
  {
    id: "openai",
    label: "OpenAI",
    base_url: "https://api.openai.com/v1",
    model: "gpt-4o-mini",
    api_key_env: "OPENAI_API_KEY",
    protocol: "openai-chat",
  },
  {
    id: "anthropic",
    label: "Anthropic Claude",
    base_url: "https://api.anthropic.com/v1",
    model: "claude-sonnet-4-5",
    api_key_env: "ANTHROPIC_API_KEY",
    protocol: "openai-chat",
  },
  {
    id: "anthropic-native",
    label: "Anthropic Claude（原生协议）",
    base_url: "https://api.anthropic.com",
    model: "claude-sonnet-4-5",
    api_key_env: "ANTHROPIC_API_KEY",
    protocol: "anthropic",
  },
  {
    id: "gemini",
    label: "Google Gemini",
    base_url: "https://generativelanguage.googleapis.com/v1beta/openai",
    model: "gemini-2.5-flash",
    api_key_env: "GEMINI_API_KEY",
    protocol: "openai-chat",
  },
  {
    id: "xai",
    label: "xAI Grok",
    base_url: "https://api.x.ai/v1",
    model: "grok-4",
    api_key_env: "XAI_API_KEY",
    protocol: "openai-chat",
  },
  {
    id: "openrouter",
    label: "OpenRouter",
    base_url: "https://openrouter.ai/api/v1",
    model: "openai/gpt-4o-mini",
    api_key_env: "OPENROUTER_API_KEY",
    protocol: "openai-chat",
  },
  {
    id: "ollama",
    label: "Ollama 本地",
    base_url: OLLAMA_BASE_URL,
    model: "qwen3:8b",
    api_key_env: null,
    protocol: "openai-chat",
  },
];

const EMBEDDING_PRESETS: VendorPreset[] = [
  {
    id: "dashscope-embedding",
    label: "通义千问（阿里云百炼）",
    base_url: "https://dashscope.aliyuncs.com/compatible-mode/v1",
    model: "text-embedding-v4",
    api_key_env: "DASHSCOPE_API_KEY",
    protocol: null,
  },
  {
    id: "siliconflow-embedding",
    label: "硅基流动 SiliconFlow",
    base_url: "https://api.siliconflow.cn/v1",
    model: "BAAI/bge-m3",
    api_key_env: "SILICONFLOW_API_KEY",
    protocol: null,
  },
  {
    id: "openai-embedding",
    label: "OpenAI",
    base_url: "https://api.openai.com/v1",
    model: "text-embedding-3-small",
    api_key_env: "OPENAI_API_KEY",
    protocol: null,
  },
  {
    id: "zhipu-embedding",
    label: "智谱 GLM",
    base_url: "https://open.bigmodel.cn/api/paas/v4",
    model: "embedding-3",
    api_key_env: "ZHIPUAI_API_KEY",
    protocol: null,
  },
  {
    id: "ollama-embedding",
    label: "Ollama 本地",
    base_url: OLLAMA_BASE_URL,
    model: "bge-m3",
    api_key_env: null,
    protocol: null,
  },
];

const RERANK_PRESETS: VendorPreset[] = [
  {
    id: "siliconflow-rerank",
    label: "硅基流动 SiliconFlow",
    base_url: "https://api.siliconflow.cn/v1",
    model: "BAAI/bge-reranker-v2-m3",
    api_key_env: "SILICONFLOW_API_KEY",
    protocol: null,
  },
];

export const CHANNEL_PRESETS: Record<ChannelName, VendorPreset[]> = {
  llm: LLM_PRESETS,
  embedding: EMBEDDING_PRESETS,
  rerank: RERANK_PRESETS,
};

// 文件层确证不可解析时表单的显示基底：按「未设置」渲染，不伪造服务端读数
export const BLANK_CHANNEL_VIEW: ChannelSettingsView = {
  base_url: null,
  model: null,
  api_key_env: null,
  protocol: null,
  api_key_set: false,
  env_overrides: [],
};

// 与内核 SIKU_LLM_* / SIKU_EMBEDDING_* / SIKU_RERANK_* 前缀一致，用于占位示例
export const CHANNEL_KEY_ENV_PREFIX: Record<ChannelName, string> = {
  llm: "SIKU_LLM",
  embedding: "SIKU_EMBEDDING",
  rerank: "SIKU_RERANK",
};
