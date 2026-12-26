/**
 * 异步页面门控通用件（F2）：四视图同构的三段门控（重试卡 / 加载条）收敛于此。
 * 各视图仍自持 missing 空态与内容渲染，这里只覆盖「加载中」「读取失败可重试」
 * 两个逐字同构的分支。
 */
import { Alert, Button, Group, Loader } from "@mantine/core";

/** 读取失败重试卡：红色告警 + 重试按钮；title 区分「读取/刷新」失败场景。 */
export function RetryCard({
  title,
  message,
  retryLabel = "重试读取",
  onRetry,
}: {
  title: string;
  message: string;
  /** 重试按钮文案；刷新失败场景传「重试刷新」等差异文案 */
  retryLabel?: string;
  onRetry: () => void;
}) {
  return (
    <Alert className="status-card" color="red" role="alert" title={title}>
      <p>{message}</p>
      <Button
        variant="default"
        type="button"
        className="button-secondary"
        onClick={onRetry}
      >
        {retryLabel}
      </Button>
    </Alert>
  );
}

/** 加载条：Loader + 状态文案（aria-live 播报），对应各视图「正在读取…」。 */
export function LoadingLine({ label }: { label: string }) {
  return (
    <Group
      className="settings-loading"
      role="status"
      aria-live="polite"
      gap="sm"
    >
      <Loader size="sm" />
      {label}
    </Group>
  );
}
