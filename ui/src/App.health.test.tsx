import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import App from "./App";
import { render } from "./test-utils";

const settings = {
  llm: { configured: true, model: "fake-answer" },
  embedding: { configured: true, model: "fake-embedding" },
  rerank: { configured: false, model: null },
  ask_readiness: { ready: true, missing: [], invalid: [] },
  warnings: [],
  invalid_config_file_overwritten: false,
};

const answer = {
  request_id: "request-123",
  question: "连接测试",
  answer: "服务可用。",
  insufficient_evidence: false,
  citations: [],
  retrieval: { top_k: 6, candidate_k: 30, result_count: 1 },
  model: "fake-answer",
};

function response(payload: unknown): Promise<Response> {
  return Promise.resolve({
    ok: true,
    json: () => Promise.resolve(payload),
  } as Response);
}

describe("问答服务状态并发", () => {
  it("迟到的健康检查失败不能覆盖问答刚确认的服务状态", async () => {
    let failInitialHealth!: (error: Error) => void;
    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url =
        typeof input === "string"
          ? input
          : input instanceof URL
            ? input.href
            : input.url;
      const path = url.replace(/^https?:\/\/[^/]+/, "").split("?")[0] ?? "";
      if (path === "/api/health") {
        return new Promise<Response>((_resolve, reject) => {
          failInitialHealth = reject;
        });
      }
      if (path === "/api/settings") return response(settings);
      if (path === "/api/ask") return response(answer);
      throw new Error(`unexpected fetch: ${url}`);
    });
    const user = userEvent.setup();

    render(<App />);
    await waitFor(() => expect(failInitialHealth).toBeTypeOf("function"));
    await user.type(screen.getByLabelText("你的问题"), "连接测试");
    await user.click(screen.getByRole("button", { name: "提交问题" }));
    expect(await screen.findByText(answer.answer)).toBeInTheDocument();

    failInitialHealth(new Error("late health failure"));
    await waitFor(() =>
      expect(screen.queryByText("服务未连接")).not.toBeInTheDocument(),
    );
  });
});
