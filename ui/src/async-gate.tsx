/**
 * 异步页面门控通用件（F2）：四视图同构的三段门控（重试卡 / 加载条）收敛于此。
 * 各视图仍自持 missing 空态与内容渲染，这里只覆盖「加载中」「读取失败可重试」
 * 两个逐字同构的分支。
 */
import type { ReactNode } from "react";
import { Alert, Button, Group, Loader } from "@mantine/core";

/** 读取失败重试卡：红色告警 + 重试按钮；title 区分「读取/刷新」失败场景。 */
export function RetryCard({
  title,
  message,
  retryLabel = "重试读取",
  onRetry,
  extraActions,
}: {
  title: string;
  message: string;
  /** 重试按钮文案；刷新失败场景传「重试刷新」等差异文案 */
  retryLabel?: string;
  onRetry: () => void;
  /** 随重试按钮并列的额外动作（如设置页坏配置的覆盖自救钮）。 */
  extraActions?: ReactNode;
}) {
  const retryButton = (
    <Button
      variant="default"
      type="button"
      className="button-secondary"
      onClick={onRetry}
    >
      {retryLabel}
    </Button>
  );
  return (
    <Alert className="status-card" color="red" role="alert" title={title}>
      <p>{message}</p>
      {extraActions !== undefined ? (
        <Group gap="sm">
          {retryButton}
          {extraActions}
        </Group>
      ) : (
        retryButton
      )}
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

/**
 * 数据面刷新失败的显式告警 + 重试入口（图谱/wiki 空态的同构块单点）：
 * 生成成功但清单/画布刷新失败不得静默，否则空态卡与成功附注同屏矛盾。
 * message 为 null 时渲染 nothing。
 */
export function RefreshFailureHint({
  message,
  disabled = false,
  onRetry,
}: {
  message: string | null;
  disabled?: boolean;
  onRetry: () => void;
}) {
  if (message === null) {
    return null;
  }
  return (
    <>
      <Alert color="red" role="alert">
        {message}
      </Alert>
      <Button
        variant="default"
        type="button"
        className="button-secondary"
        disabled={disabled}
        onClick={onRetry}
      >
        重试读取
      </Button>
    </>
  );
}
