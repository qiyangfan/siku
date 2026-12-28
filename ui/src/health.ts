/** 服务健康状态与健康轮询的共用口径（App 壳唯一写点，问答域只读）。 */
export type HealthState = "loading" | "ready" | "offline";

/** 健康轮询间隔（ms）：与壳侧 2s 进程监视分层——页面态以低频轮询为准。 */
export const HEALTH_POLL_INTERVAL_MS = 10_000;

/** 健康状态 → 服务徽章（文案，Mantine 语义色）查表。 */
export const SERVICE_STATUS_META: Record<
  HealthState,
  { label: string; color: string }
> = {
  ready: { label: "服务正常", color: "green" },
  offline: { label: "服务未连接", color: "red" },
  loading: { label: "检查服务中", color: "gray" },
};
