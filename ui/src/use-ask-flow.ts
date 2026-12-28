import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type KeyboardEvent,
  type RefObject,
} from "react";
import {
  ApiErrorCode,
  askQuestion,
  getSettings,
  isApiError,
  normalizeReadiness,
  type ApiError,
  type AskReadiness,
  type AskResponse,
  type SettingsResponse,
  connectionFallback,
} from "./api";
import {
  loadQuestionSuggestions,
  type QuestionSuggestion,
  type SuggestionState,
} from "./question-suggestions";
import { useSequencedAsync } from "./use-sequenced-async";
import type { HealthState } from "./health";
import type { ViewName } from "./navigation";

export type AskState = "idle" | "loading" | "success" | "error";

/** 问答域的完整交互面：表单状态、就绪门控、建议区与提交流程。 */
export type AskFlow = {
  question: string;
  setQuestion: (next: string) => void;
  inputRef: RefObject<HTMLTextAreaElement | null>;
  askState: AskState;
  askBlocked: boolean;
  readiness: AskReadiness | null;
  localError: string | null;
  error: ApiError | null;
  answer: AskResponse | null;
  suggestionState: SuggestionState;
  suggestions: QuestionSuggestion[];
  submit: () => Promise<void>;
  onQuestionKeyDown: (event: KeyboardEvent<HTMLTextAreaElement>) => void;
  prefillQuestion: (nextQuestion: string) => void;
  askEntity: (name: string) => void;
  /** 设置保存回执的第二就绪写点：把保存后的就绪状态即时反映到问答门控。 */
  applySavedReadiness: (settings: SettingsResponse) => void;
};

/**
 * 问答域 hook：App 壳只保留路由/健康/知识失效通知，问答的表单、就绪、建议、
 * 提交与在途作废全部收敛于此。序号守卫统一走 useSequencedAsync（与各视图同轨）。
 *
 * 就绪状态在问答视图可见时拉取，并在 `knowledgeEpoch` 递增（资料库移除等操作）
 * 后重取；建议区取数同样感知知识失效——失效后不再展示旧语料派生的推荐问题。
 */
export function useAskFlow(options: {
  health: HealthState;
  view: ViewName;
  knowledgeEpoch: number;
  markHealth: (mark: "ready" | "offline") => void;
  goToAsk: () => void;
}): AskFlow {
  const { health, view, knowledgeEpoch, markHealth, goToAsk } = options;
  const [question, setQuestion] = useState("");
  const [readiness, setReadiness] = useState<AskReadiness | null>(null);
  const [questionSuggestions, setQuestionSuggestions] = useState<
    QuestionSuggestion[]
  >([]);
  const [suggestionState, setSuggestionState] =
    useState<SuggestionState>("idle");
  const [askState, setAskState] = useState<AskState>("idle");
  const [answer, setAnswer] = useState<AskResponse | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [localError, setLocalError] = useState<string | null>(null);
  const [focusRequest, setFocusRequest] = useState(0);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const handledFocusRequestRef = useRef(0);
  const askSeq = useSequencedAsync();
  const readinessSeq = useSequencedAsync();

  // 问答视图可见时拉取就绪状态；失败置 null，不阻塞提交。
  const refreshReadiness = useCallback(async () => {
    const seq = readinessSeq.begin();
    try {
      const settings = await getSettings();
      if (readinessSeq.isCurrent(seq)) {
        setReadiness(normalizeReadiness(settings.ask_readiness));
      }
    } catch {
      if (readinessSeq.isCurrent(seq)) {
        setReadiness(null);
      }
    }
  }, [readinessSeq]);

  useEffect(() => {
    if (view === "ask") {
      void Promise.resolve().then(refreshReadiness);
      return () => readinessSeq.invalidate();
    }
  }, [view, refreshReadiness, knowledgeEpoch, readinessSeq]);

  // 建议区复位走渲染期派生：view/health 变化时立即复位，effect 只负责取数。
  const suggestionKey = `${view}:${health}:${knowledgeEpoch}`;
  const [suggestionKeyState, setSuggestionKeyState] = useState(suggestionKey);
  if (suggestionKeyState !== suggestionKey) {
    setSuggestionKeyState(suggestionKey);
    setQuestionSuggestions([]);
    setSuggestionState(
      view === "ask" && health === "ready" ? "loading" : "idle",
    );
  }

  useEffect(() => {
    if (view !== "ask" || health !== "ready") {
      return;
    }
    let current = true;
    void loadQuestionSuggestions(() => current)
      .then((loaded) => {
        if (loaded !== null) {
          setQuestionSuggestions(loaded.suggestions);
          setSuggestionState(loaded.state);
        }
      })
      .catch(() => {
        if (current) {
          setQuestionSuggestions([]);
          setSuggestionState("unavailable");
        }
      });
    return () => {
      current = false;
    };
    // knowledgeEpoch：知识失效（移除/重建）后建议同步重取，不展示陈旧推荐。
  }, [health, view, knowledgeEpoch]);

  useEffect(() => {
    if (view === "ask" && focusRequest !== handledFocusRequestRef.current) {
      handledFocusRequestRef.current = focusRequest;
      inputRef.current?.focus();
    }
  }, [focusRequest, view]);

  // 未就绪门控：置灰提交 + 引导卡片；readiness 为 null（加载中/获取失败）不阻塞
  const askBlocked = readiness !== null && !readiness.ready;

  const prefillQuestion = useCallback(
    (nextQuestion: string) => {
      setQuestion(nextQuestion);
      // 预填新问题先清旧答案；作废序号丢弃在途回答。
      askSeq.invalidate();
      setAnswer(null);
      setAskState("idle");
      setError(null);
      setLocalError(null);
      goToAsk();
      setFocusRequest((request) => request + 1);
    },
    [askSeq, goToAsk],
  );

  const askEntity = useCallback(
    (name: string) => prefillQuestion(`请介绍「${name}」。`),
    [prefillQuestion],
  );

  const submit = useCallback(async () => {
    // 置灰之外的第二道校验：拦截 Enter 键等绕过按钮的提交路径
    if (askBlocked) {
      return;
    }
    const normalized = question.trim();
    if (!normalized) {
      setLocalError("请输入问题后再提交。");
      inputRef.current?.focus();
      return;
    }
    setLocalError(null);
    setError(null);
    setAnswer(null);
    setAskState("loading");
    const seq = askSeq.begin();
    try {
      const response = await askQuestion(normalized);
      if (!askSeq.isCurrent(seq)) {
        return;
      }
      setAnswer(response);
      setAskState("success");
      void markHealth("ready");
    } catch (caught: unknown) {
      if (!askSeq.isCurrent(seq)) {
        return;
      }
      if (!isApiError(caught) || caught.code === ApiErrorCode.connectionError) {
        void markHealth("offline");
      }
      setError(
        isApiError(caught)
          ? caught
          : {
              code: ApiErrorCode.connectionError,
              message: connectionFallback(caught),
            },
      );
      setAskState("error");
    }
  }, [askBlocked, askSeq, markHealth, question]);

  const onQuestionKeyDown = useCallback(
    (event: KeyboardEvent<HTMLTextAreaElement>) => {
      if (event.key === "Enter" && !event.shiftKey) {
        event.preventDefault();
        if (askState !== "loading") {
          void submit();
        }
      }
    },
    [askState, submit],
  );

  const applySavedReadiness = useCallback(
    (settings: SettingsResponse) => {
      readinessSeq.invalidate();
      setReadiness(normalizeReadiness(settings.ask_readiness));
    },
    [readinessSeq],
  );

  return {
    question,
    setQuestion,
    inputRef,
    askState,
    askBlocked,
    readiness,
    localError,
    error,
    answer,
    suggestionState,
    suggestions: questionSuggestions,
    submit,
    onQuestionKeyDown,
    prefillQuestion,
    askEntity,
    applySavedReadiness,
  };
}
