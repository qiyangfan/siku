import { Alert, Button, Group, Loader, Paper, Stack } from "@mantine/core";
import { useCallback, useEffect, useState } from "react";
import {
  buildGraph,
  connectionFallback,
  generateWiki,
  getWikiEntries,
  getWikiEntry,
  isApiError,
  type AskReadiness,
  type WikiEntries,
  type WikiEntryDetail,
} from "./api";
import { handleMarkdownClick, renderMarkdown } from "./markdown";
import { LlmReadinessHint } from "./LlmReadinessHint";
import { useAskReadiness } from "./use-ask-readiness";
import { formatDateTime } from "./datetime";
import { useSequencedAsync } from "./use-sequenced-async";
import { useDetailResource } from "./use-detail-resource";

// 图谱产物缺失的稳定错误码（HTTP 层归一）：生成请求实测发现后切换为构建引导
function isGraphMissingCode(caught: unknown): boolean {
  return (
    isApiError(caught) &&
    (caught.code === "graph_artifacts_missing" ||
      caught.code === "graph_missing")
  );
}

// wiki 生成/图谱构建流程状态（F11）：加载态（missing/loadError）不并入
type WikiFlow = {
  phase: "idle" | "buildingGraph" | "generating";
  note: string | null;
  error: string | null;
};

function WikiMissingState({
  graphMissingKnown,
  flow,
  loadError,
  onRetry,
  onBuildGraph,
  onGenerate,
  onGoToSettings,
  readiness,
}: {
  graphMissingKnown: boolean;
  flow: WikiFlow;
  loadError: string | null;
  onRetry: () => void;
  onBuildGraph: () => void;
  onGenerate: () => void;
  onGoToSettings: () => void;
  readiness: AskReadiness | null;
}) {
  const flowBusy = flow.phase !== "idle";
  // 按钮文案查表：进行中显示对应操作提示，空闲回落到动作词（F11）
  const flowBusyLabel: Record<WikiFlow["phase"], string> = {
    idle: "",
    buildingGraph: "构建中…（可能需要几分钟）",
    generating: "生成中…（可能需要几分钟）",
  };
  return (
    <section className="wiki-view" aria-labelledby="wiki-title">
      <div className="wiki-header">
        <div>
          <h2 id="wiki-title">wiki</h2>
          <p className="hint">LLM 生成的社区总目，只读阅读。</p>
        </div>
      </div>
      <Alert
        className="library-empty"
        color="gray"
        role="note"
        title="wiki 尚未生成"
      >
        {graphMissingKnown ? (
          <p>
            wiki
            由图谱社区摘要生成，而图谱尚未构建；先构建图谱（使用「设置」中配置的
            LLM 通道，可能需要几分钟），完成后自动继续生成 wiki。
          </p>
        ) : (
          <p>
            wiki 由图谱社区摘要生成，使用「设置」中配置的 LLM
            通道；生成可能需要几分钟。
          </p>
        )}
        <LlmReadinessHint
          readiness={readiness}
          onGoToSettings={onGoToSettings}
        />
        {flow.note !== null && (
          <p className="hint" role="status">
            {flow.note}
          </p>
        )}
        {flow.error !== null && (
          <Alert color="red" role="alert">
            {flow.error}
          </Alert>
        )}
        {/* 生成成功但清单刷新失败（loadListing 内部吞错）不得静默 */}
        {loadError !== null && (
          <Alert color="red" role="alert">
            {loadError}
          </Alert>
        )}
        {loadError !== null && (
          <Button
            variant="default"
            type="button"
            className="button-secondary"
            disabled={flowBusy}
            onClick={onRetry}
          >
            重试读取
          </Button>
        )}
        {graphMissingKnown ? (
          <Button type="button" disabled={flowBusy} onClick={onBuildGraph}>
            {flow.phase === "idle" ? "构建图谱" : flowBusyLabel[flow.phase]}
          </Button>
        ) : (
          <Button type="button" disabled={flowBusy} onClick={onGenerate}>
            {flow.phase === "generating"
              ? flowBusyLabel.generating
              : "生成 wiki"}
          </Button>
        )}
      </Alert>
    </section>
  );
}

function WikiDetailPane({
  loadingDetail,
  detailError,
  selected,
  onBack,
}: {
  loadingDetail: boolean;
  detailError: string | null;
  selected: WikiEntryDetail | null;
  onBack: () => void;
}) {
  return (
    <div className="wiki-pane wiki-detail-pane">
      <Button
        type="button"
        variant="subtle"
        className="mobile-back"
        aria-label="返回 wiki 列表"
        onClick={onBack}
      >
        ← 返回 wiki 列表
      </Button>
      {loadingDetail && (
        <Group
          className="settings-loading"
          role="status"
          aria-live="polite"
          gap="sm"
        >
          <Loader size="sm" />
          正在加载条目…
        </Group>
      )}
      {detailError !== null && (
        <Alert
          className="status-card"
          color="red"
          role="alert"
          title="条目读取失败"
        >
          {detailError}
        </Alert>
      )}
      {!loadingDetail && selected !== null && (
        <Paper
          component="article"
          withBorder
          radius="md"
          shadow="xs"
          className="wiki-reader"
          aria-labelledby="wiki-entry-title"
        >
          <header className="wiki-reader-head">
            <h3 id="wiki-entry-title">{selected.title}</h3>
            <p className="wiki-freshness" role="note">
              生成于 {formatDateTime(selected.generated_at)} ·
              图谱更新后可点击「重新生成 wiki」刷新总目
            </p>
          </header>
          {/* 点击委托给内容中的链接；键盘 Enter 同样触发 click 冒泡，容器本身不可交互 */}
          {/* eslint-disable-next-line jsx-a11y/click-events-have-key-events, jsx-a11y/no-static-element-interactions */}
          <div
            className="markdown-body"
            onClick={handleMarkdownClick}
            // 内容经 renderMarkdown（DOMPurify 清洗）产出安全只读 HTML，
            // 链接导航经 handleMarkdownClick 拦截（只读视图不跳转）
            // eslint-disable-next-line @eslint-react/dom-no-dangerously-set-innerhtml -- 上游 DOMPurify 已清洗
            dangerouslySetInnerHTML={{
              __html: renderMarkdown(selected.content),
            }}
          />
        </Paper>
      )}
      {!loadingDetail && selected === null && detailError === null && (
        <Alert
          className="library-empty"
          color="gray"
          role="note"
          title="从左侧选择一个条目"
        >
          <p>条目按社区编号排列，汇总该社区实体的摘要与关键关系。</p>
        </Alert>
      )}
    </div>
  );
}

export function WikiView({ onGoToSettings }: { onGoToSettings: () => void }) {
  const readiness = useAskReadiness();
  const [listing, setListing] = useState<WikiEntries | null>(null);
  const [missing, setMissing] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  // 图谱产物缺失被生成请求实测发现后置位，空态由「生成 wiki」切换为「构建图谱」两段式引导
  const [graphMissingKnown, setGraphMissingKnown] = useState(false);
  // 流程（生成/构建）状态归一：phase 区分空闲与两个互斥的进行中操作（F11）
  const [flow, setFlow] = useState<WikiFlow>({
    phase: "idle",
    note: null,
    error: null,
  });
  const listingSeq = useSequencedAsync();
  const generateSeq = useSequencedAsync();
  const buildSeq = useSequencedAsync();
  const entryResource = useDetailResource(getWikiEntry, connectionFallback);
  const selected = entryResource.selected;
  const detailError = entryResource.error;
  const loadingDetail = entryResource.loading;

  const loadListing = useCallback(async () => {
    const seq = listingSeq.begin();
    try {
      const next = await getWikiEntries();
      if (!listingSeq.isCurrent(seq)) {
        return;
      }
      setListing(next);
      setMissing(false);
      setLoadError(null);
    } catch (caught: unknown) {
      if (!listingSeq.isCurrent(seq)) {
        return;
      }
      if (isApiError(caught) && caught.code === "wiki_missing") {
        setMissing(true);
      } else {
        setLoadError(connectionFallback(caught));
      }
    }
  }, [listingSeq]);

  useEffect(() => {
    // 取数落到异步续体：effect 体内不直接触发 setState，避免提交阶段级联渲染
    void Promise.resolve().then(loadListing);
  }, [loadListing]);

  // wiki 生成（等价 `siku wiki`，全量幂等）；返回是否成功，供图谱构建后续跑判定。
  // 真实 LLM 摘要可达分钟级，请求期不设前端超时
  const runGenerate = useCallback(async (): Promise<boolean> => {
    const seq = generateSeq.begin();
    setFlow({ phase: "generating", note: null, error: null });
    try {
      const report = await generateWiki();
      if (!generateSeq.isCurrent(seq)) {
        return false;
      }
      // 无论是否 empty_graph，成功响应都要清除过期的图谱缺失状态。
      setGraphMissingKnown(false);
      if (report.empty_graph) {
        setFlow((prev) => ({
          ...prev,
          phase: "idle",
          note: "图谱中没有可摘要的社区，未产出 wiki 条目。",
        }));
        return false;
      }
      setFlow((prev) => ({
        ...prev,
        phase: "idle",
        note: `wiki 已生成：${report.entries} 个条目（LLM 调用 ${report.llm_calls} 次）。`,
      }));
      return true;
    } catch (caught: unknown) {
      if (!generateSeq.isCurrent(seq)) {
        return false;
      }
      if (isGraphMissingCode(caught)) {
        setGraphMissingKnown(true);
        setFlow((prev) => ({ ...prev, phase: "idle" }));
      } else {
        setFlow((prev) => ({
          ...prev,
          phase: "idle",
          error: connectionFallback(caught),
        }));
      }
      return false;
    } finally {
      if (generateSeq.isCurrent(seq)) {
        setFlow((prev) =>
          prev.phase === "generating" ? { ...prev, phase: "idle" } : prev,
        );
      }
    }
  }, [generateSeq]);

  // 生成成功后刷新清单并清空旧选中条目：重新生成可能改写内容，防新旧同屏误读
  const runGenerateAndRefresh = useCallback(async () => {
    const ok = await runGenerate();
    if (!ok) {
      return;
    }
    entryResource.reset();
    await loadListing();
  }, [runGenerate, loadListing, entryResource]);

  // 空态两段式后半段：图谱构建成功后自动续跑 wiki 生成（用户意图就是要 wiki）
  const runBuildGraphThenGenerate = useCallback(async () => {
    const seq = buildSeq.begin();
    setFlow({ phase: "buildingGraph", note: null, error: null });
    try {
      const report = await buildGraph();
      if (!buildSeq.isCurrent(seq)) {
        return;
      }
      if (report.empty_corpus) {
        // 空语料继续生成只会得到 empty_graph，应停在导入引导。
        setFlow((prev) => ({
          ...prev,
          phase: "idle",
          note: "语料为空：图谱为空、无可生成内容；请先在「资料库」导入笔记。",
        }));
        return;
      }
    } catch (caught: unknown) {
      if (buildSeq.isCurrent(seq)) {
        setFlow((prev) => ({
          ...prev,
          phase: "idle",
          error: connectionFallback(caught),
        }));
      }
      return;
    } finally {
      if (buildSeq.isCurrent(seq)) {
        setFlow((prev) =>
          prev.phase === "buildingGraph" ? { ...prev, phase: "idle" } : prev,
        );
      }
    }
    await runGenerateAndRefresh();
  }, [runGenerateAndRefresh, buildSeq]);

  const returnToWikiList = entryResource.reset;

  if (missing) {
    return (
      <WikiMissingState
        graphMissingKnown={graphMissingKnown}
        flow={flow}
        loadError={loadError}
        onRetry={() => void loadListing()}
        onBuildGraph={() => void runBuildGraphThenGenerate()}
        onGenerate={() => void runGenerateAndRefresh()}
        onGoToSettings={onGoToSettings}
        readiness={readiness}
      />
    );
  }

  if (loadError !== null && listing === null) {
    return (
      <Alert
        className="status-card"
        color="red"
        role="alert"
        title="wiki 清单读取失败"
      >
        <p>{loadError}</p>
        <Button
          variant="default"
          type="button"
          className="button-secondary"
          onClick={() => void loadListing()}
        >
          重试读取
        </Button>
      </Alert>
    );
  }

  if (listing === null) {
    return (
      <Group
        className="settings-loading"
        role="status"
        aria-live="polite"
        gap="sm"
      >
        <Loader size="sm" />
        正在读取 wiki 条目…
      </Group>
    );
  }

  const detailOpen = loadingDetail || selected !== null || detailError !== null;

  return (
    <Stack
      component="section"
      className="wiki-view"
      gap="lg"
      aria-labelledby="wiki-title"
    >
      <Group
        component="header"
        className="wiki-header"
        align="flex-start"
        justify="space-between"
        wrap="wrap"
      >
        <div>
          <h2 id="wiki-title">wiki</h2>
          <p className="hint">
            共 {listing.entries.length} 个社区条目；内容由模型基于语料生成。
          </p>
        </div>
        <Group className="wiki-header-actions" gap="sm" wrap="wrap">
          <Button
            variant="default"
            type="button"
            className="button-secondary"
            disabled={flow.phase !== "idle"}
            onClick={() => void runGenerateAndRefresh()}
          >
            {flow.phase === "generating"
              ? "生成中…（可能需要几分钟）"
              : "重新生成 wiki"}
          </Button>
        </Group>
      </Group>

      {flow.note !== null && (
        <p className="hint" role="status">
          {flow.note}
        </p>
      )}
      {flow.error !== null && (
        <Alert color="red" role="alert">
          {flow.error}
        </Alert>
      )}
      {/* 已建态遇图谱产物缺失：此处必须显式反馈，否则就是静默失败 */}
      {graphMissingKnown && listing !== null && (
        <Alert color="red" role="alert">
          图谱产物缺失：请先在「图谱」视图构建图谱，再重新生成 wiki。
        </Alert>
      )}
      {/* 生成成功但清单刷新失败必须显式告警，防清单静默陈旧 */}
      {loadError !== null && (
        <Alert
          className="status-card"
          color="red"
          role="alert"
          title="wiki 清单刷新失败"
        >
          <p>{loadError}</p>
          <Button
            variant="default"
            type="button"
            className="button-secondary"
            onClick={() => void loadListing()}
          >
            重试读取
          </Button>
        </Alert>
      )}

      {listing.entries.length === 0 ? (
        <Alert
          className="library-empty"
          color="gray"
          role="note"
          title="还没有 wiki 条目"
        >
          <p>
            图谱中没有可摘要的社区；导入更多笔记并「更新图谱」后，点击上方
            「重新生成 wiki」再试。
          </p>
        </Alert>
      ) : (
        <div className={`wiki-layout${detailOpen ? " wiki-detail-open" : ""}`}>
          <Paper
            component="ul"
            withBorder
            radius="md"
            shadow="xs"
            p="xs"
            className="wiki-list wiki-list-pane"
            aria-label="wiki 条目清单"
          >
            {listing.entries.map((entry) => (
              <li key={entry.community_id}>
                <Button
                  type="button"
                  className={
                    selected?.community_id === entry.community_id
                      ? "wiki-item wiki-item-active"
                      : "wiki-item"
                  }
                  variant="subtle"
                  title={entry.title}
                  onClick={() => void entryResource.open(entry.community_id)}
                >
                  <span className="wiki-item-title">{entry.title}</span>
                  <span className="wiki-item-time">
                    生成于 {formatDateTime(entry.generated_at)}
                  </span>
                </Button>
              </li>
            ))}
          </Paper>

          <WikiDetailPane
            loadingDetail={loadingDetail}
            detailError={detailError}
            selected={selected}
            onBack={returnToWikiList}
          />
        </div>
      )}
    </Stack>
  );
}
