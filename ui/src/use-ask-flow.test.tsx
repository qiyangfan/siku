import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { useAskFlow } from "./use-ask-flow";
import { jsonResponse, render } from "./test-utils";

const settings = {
  ask_readiness: { ready: true, missing: [], invalid: [] },
};

const oldNote = {
  source_id: "old-source",
  source_name: "old.md",
  note_path: "notes/old-source.md",
  source_hash: "a".repeat(64),
  extractor: "MarkdownExtractor",
};

const newNote = {
  ...oldNote,
  source_id: "new-source",
  source_name: "new.md",
  note_path: "notes/new-source.md",
};

function SuggestionHarness() {
  const [knowledgeEpoch, setKnowledgeEpoch] = useState(0);
  const askFlow = useAskFlow({
    health: "ready",
    view: "ask",
    knowledgeEpoch,
    markHealth: () => undefined,
    goToAsk: () => undefined,
  });

  return (
    <>
      <button onClick={() => setKnowledgeEpoch((epoch) => epoch + 1)}>
        更新知识
      </button>
      <div data-testid="suggestions">
        {askFlow.suggestions.map((suggestion) => (
          <p key={suggestion.question}>{suggestion.label}</p>
        ))}
      </div>
      <div data-testid="suggestion-state">{askFlow.suggestionState}</div>
    </>
  );
}

afterEach(() => {
  vi.restoreAllMocks();
});

describe("问答建议与知识更新同步", () => {
  it("立即清掉旧建议，再显示新知识对应的建议", async () => {
    let finishSecondNotesRequest!: (response: Response) => void;
    let notesRequests = 0;
    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const rawUrl = input instanceof Request ? input.url : String(input);
      const path = new URL(rawUrl, "http://localhost").pathname;
      if (path === "/api/settings") return jsonResponse(settings);
      if (path === "/api/wiki/entries") return jsonResponse({ entries: [] });
      if (path === "/api/notes") {
        notesRequests += 1;
        if (notesRequests === 1) {
          return jsonResponse({ notes: [oldNote], total: 1 });
        }
        return new Promise<Response>((resolve) => {
          finishSecondNotesRequest = resolve;
        });
      }
      if (path === "/api/notes/old-source") {
        return jsonResponse({ ...oldNote, anchors: [], content: "# 旧知识" });
      }
      if (path === "/api/notes/new-source") {
        return jsonResponse({ ...newNote, anchors: [], content: "# 新知识" });
      }
      throw new Error(`unexpected fetch: ${rawUrl}`);
    });
    const user = userEvent.setup();

    render(<SuggestionHarness />);
    expect(
      await screen.findByText("《旧知识》的核心内容是什么？"),
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "更新知识" }));
    await waitFor(() => expect(notesRequests).toBe(2));

    expect(
      screen.queryByText("《旧知识》的核心内容是什么？"),
    ).not.toBeInTheDocument();
    expect(screen.getByTestId("suggestion-state")).toHaveTextContent("loading");

    finishSecondNotesRequest(
      await jsonResponse({ notes: [newNote], total: 1 }),
    );
    expect(
      await screen.findByText("《新知识》的核心内容是什么？"),
    ).toBeInTheDocument();
  });
});
