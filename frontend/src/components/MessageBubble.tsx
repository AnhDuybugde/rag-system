"use client";

import SourcePanel from "./SourcePanel";
import type { Message } from "@/lib/types";

interface Props {
  message: Message;
}

function renderAnswer(text: string, sourceCount: number) {
  // Highlight [Source N] citations as badges
  const parts = text.split(/(\[Source \d+\])/g);
  return parts.map((part, i) => {
    const match = part.match(/\[Source (\d+)\]/);
    if (match) {
      const n = parseInt(match[1]);
      const valid = n >= 1 && n <= sourceCount;
      return (
        <sup key={i}>
          <span
            className={`inline-flex items-center px-1 py-0.5 rounded text-[10px] font-bold mx-0.5 cursor-default
              ${valid ? "bg-accent/20 text-accent border border-accent/40" : "bg-bg-hover text-muted"}`}
            title={`Source ${n}`}
          >
            {n}
          </span>
        </sup>
      );
    }
    // Lightweight markdown: bold, inline code
    const html = part
      .replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>")
      .replace(/`([^`]+)`/g, "<code>$1</code>")
      .replace(/^### (.+)$/gm, "<h3>$1</h3>")
      .replace(/^## (.+)$/gm, "<h2>$1</h2>")
      .replace(/^# (.+)$/gm, "<h1>$1</h1>")
      .replace(/^[•\-\*] (.+)$/gm, "<li>$1</li>")
      .replace(/(<li>[\s\S]*?<\/li>)/g, "<ul>$1</ul>")
      .replace(/\n\n/g, "</p><p>")
      .replace(/\n/g, "<br/>");
    return <span key={i} dangerouslySetInnerHTML={{ __html: html }} />;
  });
}

export default function MessageBubble({ message }: Props) {
  const isUser = message.role === "user";
  const srcCount = message.sources?.length ?? 0;

  if (isUser) {
    return (
      <div className="flex justify-end mb-4">
        <div className="max-w-[75%] bg-accent text-white rounded-2xl rounded-tr-sm px-4 py-3 text-sm leading-relaxed shadow-lg">
          {message.content}
        </div>
      </div>
    );
  }

  return (
    <div className="flex gap-3 mb-6">
      <div className="w-8 h-8 rounded-full bg-bg-card border border-border flex items-center justify-center text-base shrink-0 mt-0.5">
        🧠
      </div>

      <div className="flex-1 min-w-0">
        <div className="bg-bg-card border border-border rounded-2xl rounded-tl-sm px-4 py-3 shadow-md">
          {message.streaming && !message.content ? (
            <span className="cursor-blink text-muted text-sm">Đang suy nghĩ...</span>
          ) : (
            <div className="prose-chat text-sm text-slate-200 leading-relaxed">
              <p>{renderAnswer(message.content, srcCount)}</p>
            </div>
          )}
          {message.streaming && message.content && <span className="cursor-blink" />}
        </div>

        {!message.streaming && message.effectiveQuery && (
          <div className="mt-1.5 px-1 flex items-center gap-1.5 text-xs text-muted">
            <span>🔍</span>
            <span className="italic">Tìm kiếm: "{message.effectiveQuery}"</span>
          </div>
        )}

        {!message.streaming && srcCount > 0 && (
          <div className="mt-1 px-1">
            <SourcePanel sources={message.sources!} />
          </div>
        )}

        <p className="text-xs text-muted mt-1 px-1">
          {new Date(message.timestamp).toLocaleTimeString("vi-VN")}
        </p>
      </div>
    </div>
  );
}
