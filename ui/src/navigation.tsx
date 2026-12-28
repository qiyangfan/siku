import type { ReactNode } from "react";
import {
  IconAffiliate,
  IconBook,
  IconDotsVertical,
  IconFolder,
  IconMessageCircle,
  IconNotebook,
} from "@tabler/icons-react";

export type ViewName =
  "ask" | "browse" | "graph" | "wiki" | "library" | "settings";

export const NAV_ITEMS: Array<{
  name: ViewName;
  label: string;
  icon?: ReactNode;
}> = [
  {
    name: "ask",
    label: "问答",
    icon: <IconMessageCircle size={22} stroke={1.8} aria-hidden="true" />,
  },
  {
    name: "browse",
    label: "浏览",
    icon: <IconBook size={22} stroke={1.8} aria-hidden="true" />,
  },
  {
    name: "graph",
    label: "图谱",
    icon: <IconAffiliate size={22} stroke={1.8} aria-hidden="true" />,
  },
  {
    name: "wiki",
    label: "wiki",
    icon: <IconNotebook size={22} stroke={1.8} aria-hidden="true" />,
  },
  {
    name: "library",
    label: "资料库",
    icon: <IconFolder size={22} stroke={1.8} aria-hidden="true" />,
  },
  { name: "settings", label: "设置" },
];

// 移动端底部栏放前五个同级视图，设置走更多菜单（低频配置入口）
export const MOBILE_MORE_NAV: Array<{ name: ViewName; label: string }> = [
  { name: "settings", label: "设置" },
];

export const MORE_MENU_ICON = (
  <IconDotsVertical size={20} stroke={1.8} aria-hidden="true" />
);
