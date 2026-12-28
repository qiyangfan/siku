import type { ReactNode } from "react";
import { Alert, Button } from "@mantine/core";
import { handleMarkdownClick, renderMarkdown } from "./markdown";

/**
 * 列表-详情双栏的同构件（浏览笔记与 wiki 条目共用）：
 * 返回钮、只读 Markdown 渲染块、空态引导卡与列表项 active-class。
 * 各视图的详情头部（browse-meta / wiki-freshness）业务含义不同，仍自持渲染。
 */

/** 移动端详情态的返回列表钮（文案随视图，结构逐字同构）。 */
export function DetailBackButton({
  label,
  onClick,
}: {
  label: string;
  onClick: () => void;
}) {
  return (
    <Button
      type="button"
      variant="subtle"
      className="mobile-back"
      aria-label={label}
      onClick={onClick}
    >
      ← {label}
    </Button>
  );
}

/** 只读 Markdown 渲染块：DOMPurify 清洗 + 链接拦截委托（两视图同一渲染约定）。 */
export function MarkdownBody({ content }: { content: string }) {
  // 点击委托给内容中的链接；键盘 Enter 同样触发 click 冒泡，容器本身不可交互。
  // 内容经 renderMarkdown（DOMPurify 清洗）产出安全只读 HTML，
  // 链接导航经 handleMarkdownClick 拦截（只读视图不跳转）。
  return (
    // eslint-disable-next-line jsx-a11y/click-events-have-key-events, jsx-a11y/no-static-element-interactions
    <div
      className="markdown-body"
      onClick={handleMarkdownClick}
      // eslint-disable-next-line @eslint-react/dom-no-dangerously-set-innerhtml -- 上游 DOMPurify 已清洗
      dangerouslySetInnerHTML={{
        __html: renderMarkdown(content),
      }}
    />
  );
}

/** 详情空态引导卡（「从左侧选择…」）：标题与说明随视图，卡形同构。 */
export function DetailEmptyHint({
  title,
  children,
}: {
  title: string;
  children: ReactNode;
}) {
  return (
    <Alert className="library-empty" color="gray" role="note" title={title}>
      {children}
    </Alert>
  );
}
