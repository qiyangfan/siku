import { type KeyboardEvent, type RefObject } from "react";
import {
  Alert,
  Button,
  Group,
  Loader,
  Paper,
  Stack,
  Textarea,
} from "@mantine/core";
import type { ApiError, AskReadiness, AskResponse } from "./api";
import { describeMissing } from "./readiness-text";
import type {
  QuestionSuggestion,
  SuggestionState,
} from "./question-suggestions";
import type { AskState } from "./use-ask-flow";
import type { HealthState } from "./health";

/**
 * 问答视图面板：表单、推荐问题、就绪引导与回答展示。
 * 状态全部由 useAskFlow 持有，本组件是纯展示 + 事件转发。
 */
export function AskPanel({
  health,
  question,
  setQuestion,
  inputRef,
  localError,
  askState,
  askBlocked,
  readiness,
  suggestionState,
  questionSuggestions,
  prefillQuestion,
  onQuestionKeyDown,
  submit,
  onGoToSettings,
  error,
  answer,
}: {
  health: HealthState;
  question: string;
  setQuestion: (next: string) => void;
  inputRef: RefObject<HTMLTextAreaElement | null>;
  localError: string | null;
  askState: AskState;
  askBlocked: boolean;
  readiness: AskReadiness | null;
  suggestionState: SuggestionState;
  questionSuggestions: QuestionSuggestion[];
  prefillQuestion: (nextQuestion: string) => void;
  onQuestionKeyDown: (event: KeyboardEvent<HTMLTextAreaElement>) => void;
  submit: () => Promise<void>;
  onGoToSettings: () => void;
  error: ApiError | null;
  answer: AskResponse | null;
}) {
  return (
    <Stack gap={0}>
      <Paper
        component="form"
        className="question-card"
        withBorder
        shadow="xs"
        radius="md"
        p="lg"
        onSubmit={(event) => {
          event.preventDefault();
          if (askState !== "loading") void submit();
        }}
      >
        <Textarea
          label="你的问题"
          ref={inputRef}
          id="question"
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          onKeyDown={onQuestionKeyDown}
          placeholder="输入你想了解的内容"
          rows={4}
          className="question-input"
          aria-describedby={
            localError ? "question-hint question-error" : "question-hint"
          }
          aria-invalid={localError !== null}
        />
        {health === "ready" && (
          <QuestionSuggestions
            state={suggestionState}
            suggestions={questionSuggestions}
            onSelect={prefillQuestion}
          />
        )}
        <Group
          className="question-footer"
          justify="space-between"
          align="center"
          wrap="wrap"
        >
          <p id="question-hint" className="hint">
            {askBlocked
              ? "配置模型端点后即可提问"
              : "Enter 提交 · Shift + Enter 换行"}
          </p>
          <Button
            type="submit"
            loading={askState === "loading"}
            disabled={askBlocked}
          >
            {askState === "loading" ? "检索与回答中…" : "提交问题"}
          </Button>
        </Group>
        {localError && (
          <Alert id="question-error" color="red" role="alert" title="无法提交">
            {localError}
          </Alert>
        )}
      </Paper>

      {askBlocked && readiness && (
        <Alert
          className="status-card status-warning"
          color="yellow"
          role="status"
          title="问答尚未就绪——模型端点未配置"
        >
          <div>
            <p>
              {describeMissing(readiness.missing)}
              配置保存后免重启生效，回到本页即可提交问题。
            </p>
          </div>
          <Button
            type="button"
            className="button-secondary"
            variant="default"
            onClick={onGoToSettings}
          >
            去设置
          </Button>
        </Alert>
      )}

      {askState === "loading" && (
        <Alert
          className="answer-card loading-card"
          role="status"
          aria-live="polite"
          title="正在从本地知识库寻找依据"
          icon={<Loader size="sm" aria-hidden="true" />}
        >
          <p>回答只会基于本次检索到的片段。</p>
        </Alert>
      )}

      {askState === "error" && error && (
        <Alert
          className="status-card status-error"
          color="red"
          role="alert"
          title={error.code}
        >
          <strong>{error.message}</strong>
          <Button
            type="button"
            className="button-secondary"
            variant="default"
            onClick={() => void submit()}
          >
            重试问答
          </Button>
        </Alert>
      )}

      {askState === "success" && answer && (
        <Paper
          component="article"
          withBorder
          shadow="xs"
          radius="md"
          p="xl"
          className="answer-card"
          aria-labelledby="answer-title"
        >
          <div className="answer-heading">
            <div>
              <p className="eyebrow">ANSWER</p>
              <h2 id="answer-title">
                {answer.insufficient_evidence ? "证据不足" : "回答"}
              </h2>
            </div>
            <span className="result-count">
              {answer.retrieval.result_count} 条检索片段
            </span>
          </div>
          <p
            className={
              answer.insufficient_evidence
                ? "answer-text answer-muted"
                : "answer-text"
            }
          >
            {answer.answer}
          </p>
          {!answer.insufficient_evidence && answer.citations.length > 0 && (
            <section className="sources" aria-labelledby="sources-title">
              <div className="sources-heading">
                <h3 id="sources-title">来源依据</h3>
                <span>{answer.citations.length} 条引用</span>
              </div>
              <div className="citation-list">
                {answer.citations.map((citation) => (
                  <details key={citation.citation_id} className="citation">
                    <summary>
                      <span className="citation-id">
                        {citation.citation_id}
                      </span>
                      <span className="citation-source">
                        {citation.source_name}
                      </span>
                      <span className="citation-anchor">{citation.anchor}</span>
                    </summary>
                    <div className="citation-body">
                      <p className="citation-path">{citation.note_path}</p>
                      <p>{citation.text}</p>
                    </div>
                  </details>
                ))}
              </div>
            </section>
          )}
          <footer className="answer-meta">
            <span>模型：{answer.model}</span>
            <span className="request-id" title={answer.request_id}>
              request_id：{answer.request_id}
            </span>
          </footer>
        </Paper>
      )}
    </Stack>
  );
}

/** 提问建议区：加载/推荐/空/不可得四态；推荐点击交由上层预填并切回问答。 */
function QuestionSuggestions({
  state,
  suggestions,
  onSelect,
}: {
  state: SuggestionState;
  suggestions: QuestionSuggestion[];
  onSelect: (nextQuestion: string) => void;
}) {
  return (
    <section className="question-suggestions" aria-label="基于内容的提问建议">
      <p className="question-suggestions-title">来自你的知识库</p>
      {(state === "idle" || state === "loading") && (
        <Group
          className="suggestions-loading"
          role="status"
          aria-live="polite"
          gap="xs"
        >
          <Loader size="xs" />
          <span className="hint">正在读取推荐问题…</span>
        </Group>
      )}
      {state === "ready" && (
        <div className="question-suggestion-list">
          {suggestions.map((suggestion) => (
            <Button
              key={suggestion.question}
              type="button"
              variant="default"
              className="question-suggestion"
              aria-label={suggestion.question}
              title={suggestion.question}
              onClick={() => onSelect(suggestion.question)}
            >
              {suggestion.label}
            </Button>
          ))}
        </div>
      )}
      {state === "empty" && (
        <p className="hint">导入资料或生成 wiki 后，会根据已有内容推荐问题。</p>
      )}
      {state === "unavailable" && (
        <p className="hint">暂时无法读取推荐内容，你仍可以直接输入问题。</p>
      )}
    </section>
  );
}
