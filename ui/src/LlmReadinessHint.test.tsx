import { screen } from "@testing-library/react";
import { render } from "./test-utils";
import { describe, expect, it } from "vitest";
import { LlmReadinessHint } from "./LlmReadinessHint";
import type { AskReadiness } from "./api";

function ready(): AskReadiness {
  return { ready: true, missing: [], invalid: [] };
}

function withInvalid(): AskReadiness {
  return { ready: false, missing: [], invalid: ["llm.protocol"] };
}

function missingKey(): AskReadiness {
  return { ready: false, missing: ["llm.api_key"], invalid: [] };
}

describe("LlmReadinessHint", () => {
  it("llm 通道 invalid 时给无效变体与去设置入口，不说已就绪", () => {
    render(
      <LlmReadinessHint readiness={withInvalid()} onGoToSettings={() => {}} />,
    );

    const note = screen.getByText(/配置无效/);
    expect(note).toHaveTextContent("环境变量层");
    expect(screen.getByRole("button", { name: "去设置" })).toBeInTheDocument();
    expect(screen.queryByText(/模型通道已就绪/)).not.toBeInTheDocument();
  });

  it("仅缺凭证时保持既有缺失变体", () => {
    render(
      <LlmReadinessHint readiness={missingKey()} onGoToSettings={() => {}} />,
    );

    expect(screen.getByText(/API key 未配置/)).toBeInTheDocument();
  });

  it("就绪且无 invalid 时展示就绪文案", () => {
    render(<LlmReadinessHint readiness={ready()} onGoToSettings={() => {}} />);

    expect(screen.getByText(/模型通道已就绪/)).toBeInTheDocument();
  });

  it("readiness 为 null 时静默省略（加载中/读取失败）", () => {
    render(<LlmReadinessHint readiness={null} onGoToSettings={() => {}} />);

    expect(screen.queryByText(/模型通道已就绪/)).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "去设置" }),
    ).not.toBeInTheDocument();
  });
});
