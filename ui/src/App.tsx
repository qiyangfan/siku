import { useCallback, useEffect, useState } from "react";
import { useMediaQuery } from "@mantine/hooks";
import {
  Alert,
  Badge,
  Button,
  Container,
  Group,
  Menu,
  Stack,
  Tabs,
} from "@mantine/core";
import { checkHealth } from "./api";
import {
  HEALTH_POLL_INTERVAL_MS,
  SERVICE_STATUS_META,
  type HealthState,
} from "./health";
import {
  MOBILE_MORE_NAV,
  MORE_MENU_ICON,
  NAV_ITEMS,
  type ViewName,
} from "./navigation";
import { BrowseView } from "./BrowseView";
import { GraphView } from "./GraphView";
import { LibraryView } from "./LibraryView";
import { SettingsView } from "./SettingsView";
import { ThemeToggle } from "./ThemeToggle";
import { WikiView } from "./WikiView";
import { AskPanel } from "./ask-panel";
import { useAskFlow } from "./use-ask-flow";
import { useSequencedAsync } from "./use-sequenced-async";
import "./styles.css";

function App() {
  const [view, setView] = useState<ViewName>("ask");
  const isMobileViewport = useMediaQuery("(max-width: 40rem)", false, {
    getInitialValueInEffect: false,
  });
  const [health, setHealth] = useState<HealthState>("loading");
  const healthSeq = useSequencedAsync();
  // 资料库移除等操作后递增，触发派生缓存重取（就绪状态与建议区共用同一失效信号）。
  const [knowledgeEpoch, setKnowledgeEpoch] = useState(0);
  const handleKnowledgeInvalidated = useCallback(() => {
    setKnowledgeEpoch((epoch) => epoch + 1);
  }, []);

  // 唯一写点：refreshHealth 负责健康状态的全部落盘。
  // - 无参/显式 false：主动刷新，先置 loading（挂载与手动重试）
  // - silent=true：轮询与提交后的状态同步，不触发 loading 抖动
  // - mark="ready"/"offline"：提交路径的即时权威结论（ask 成功=可达、
  //   连接错误=不可达），不再反查 /api/health，防止瞬时翻回旧结论
  const refreshHealth = useCallback(
    async (options?: { silent?: boolean; mark?: "ready" | "offline" }) => {
      const { silent = false, mark } = options ?? {};
      if (mark !== undefined) {
        healthSeq.invalidate();
        setHealth(mark);
        return;
      }
      const seq = healthSeq.begin();
      if (!silent) {
        setHealth("loading");
      }
      try {
        await checkHealth();
        if (healthSeq.isCurrent(seq)) {
          setHealth("ready");
        }
      } catch {
        if (healthSeq.isCurrent(seq)) {
          setHealth("offline");
        }
      }
    },
    [healthSeq],
  );

  useEffect(() => {
    // 取数落到异步续体：effect 体内不直接触发 setState，避免提交阶段级联渲染
    void Promise.resolve().then(() => refreshHealth());
  }, [refreshHealth]);

  useEffect(() => {
    const timer = window.setInterval(() => {
      void refreshHealth({ silent: true });
    }, HEALTH_POLL_INTERVAL_MS);
    return () => window.clearInterval(timer);
  }, [refreshHealth]);

  // 问答域（表单/就绪/建议/提交）整体下沉；壳只提供健康标记、视图切换与失效信号。
  const askFlow = useAskFlow({
    health,
    view,
    knowledgeEpoch,
    markHealth: useCallback(
      (mark: "ready" | "offline") => {
        void refreshHealth({ mark });
      },
      [refreshHealth],
    ),
    goToAsk: useCallback(() => setView("ask"), []),
  });

  const moreView = MOBILE_MORE_NAV.some((item) => item.name === view);
  // 移动端可见集 = 全量导航去掉 ⋮ 菜单项。
  const mobileNavItems = NAV_ITEMS.filter(
    (item) => !MOBILE_MORE_NAV.some((more) => more.name === item.name),
  );
  const visibleNavItems = isMobileViewport ? mobileNavItems : NAV_ITEMS;
  const serviceStatus = SERVICE_STATUS_META[health];

  return (
    <main className="app-shell" data-view={view}>
      <Container
        component="section"
        size="md"
        className="workspace"
        aria-labelledby="page-title"
      >
        <Stack component="header" className="page-header" gap="sm">
          <Group
            className="page-status"
            justify="space-between"
            align="center"
            wrap="nowrap"
          >
            <p className="eyebrow">SIKU / LOCAL KNOWLEDGE</p>
            <Group className="header-actions" gap="sm" wrap="nowrap">
              <ThemeToggle />
              <Badge
                className="service-status"
                color={serviceStatus.color}
                variant="light"
                aria-live="polite"
              >
                {serviceStatus.label}
              </Badge>
              <div className="mobile-more-menu">
                <Menu position="bottom-end" offset={8} withinPortal>
                  <Menu.Target>
                    <Button
                      type="button"
                      variant="subtle"
                      className="mobile-more-trigger"
                      aria-label="更多视图"
                      aria-current={moreView ? "page" : undefined}
                      data-active={moreView || undefined}
                    >
                      {MORE_MENU_ICON}
                    </Button>
                  </Menu.Target>
                  <Menu.Dropdown
                    className="mobile-more-dropdown"
                    aria-label="更多视图"
                  >
                    <Menu.Label>其他视图</Menu.Label>
                    {MOBILE_MORE_NAV.map((item) => (
                      <Menu.Item
                        key={item.name}
                        onClick={() => setView(item.name)}
                      >
                        {item.label}
                      </Menu.Item>
                    ))}
                  </Menu.Dropdown>
                </Menu>
              </div>
            </Group>
          </Group>
          <div className="page-intro">
            <h1 id="page-title">问问你的知识库</h1>
            <p className="subtitle">从本地事实层检索，再给出可核验的回答。</p>
          </div>
        </Stack>

        {health === "offline" && (
          <Alert
            className="status-card status-warning service-offline-alert"
            color="yellow"
            role="status"
            title="无法连接本地服务"
          >
            <p>
              浏览器页面无法启动本地进程。浏览器模式请在终端运行{" "}
              <code>siku serve --with-ui</code>
              ；桌面应用可在恢复页选择“重新启动本地服务”。
            </p>
            <Button
              type="button"
              className="button-secondary"
              variant="default"
              onClick={() => void refreshHealth()}
            >
              检查连接
            </Button>
          </Alert>
        )}

        <Tabs
          className="view-tabs"
          value={view}
          variant="pills"
          color="siku"
          onChange={(nextView) => {
            const selectedView = NAV_ITEMS.find(
              (item) => item.name === nextView,
            );
            if (selectedView) {
              setView(selectedView.name);
            }
          }}
        >
          <nav className="view-navigation" aria-label="视图导航">
            <Tabs.List className="view-nav" aria-label="视图切换">
              {visibleNavItems.map((item) => (
                <Tabs.Tab key={item.name} className="nav-tab" value={item.name}>
                  {item.icon && (
                    <span className="mobile-nav-icon">{item.icon}</span>
                  )}
                  <span>{item.label}</span>
                </Tabs.Tab>
              ))}
            </Tabs.List>
          </nav>

          <Tabs.Panel value="settings" className="view-panel">
            {view === "settings" && (
              <SettingsView
                onSaved={(settings) => {
                  // 设置保存是就绪状态的第二写入口：保存回执即时反映到问答门控。
                  askFlow.applySavedReadiness(settings);
                }}
              />
            )}
          </Tabs.Panel>

          <Tabs.Panel value="library" className="view-panel">
            {view === "library" && (
              <LibraryView
                onKnowledgeInvalidated={handleKnowledgeInvalidated}
              />
            )}
          </Tabs.Panel>

          <Tabs.Panel value="browse" className="view-panel">
            {view === "browse" && <BrowseView />}
          </Tabs.Panel>

          <Tabs.Panel value="graph" className="view-panel">
            {view === "graph" && (
              <GraphView
                onAskEntity={askFlow.askEntity}
                onGoToSettings={() => setView("settings")}
              />
            )}
          </Tabs.Panel>

          <Tabs.Panel value="wiki" className="view-panel">
            {view === "wiki" && (
              <WikiView onGoToSettings={() => setView("settings")} />
            )}
          </Tabs.Panel>

          <Tabs.Panel value="ask" className="view-panel">
            {view === "ask" && (
              <AskPanel
                health={health}
                question={askFlow.question}
                setQuestion={askFlow.setQuestion}
                inputRef={askFlow.inputRef}
                localError={askFlow.localError}
                askState={askFlow.askState}
                askBlocked={askFlow.askBlocked}
                readiness={askFlow.readiness}
                suggestionState={askFlow.suggestionState}
                questionSuggestions={askFlow.suggestions}
                prefillQuestion={askFlow.prefillQuestion}
                onQuestionKeyDown={askFlow.onQuestionKeyDown}
                submit={askFlow.submit}
                onGoToSettings={() => setView("settings")}
                error={askFlow.error}
                answer={askFlow.answer}
              />
            )}
          </Tabs.Panel>
        </Tabs>
      </Container>
    </main>
  );
}

export default App;
