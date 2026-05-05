"use client";

import { useState } from "react";
import type { Source } from "@/lib/types";

interface Props {
  sources: Source[];
}

export default function SourcePanel({ sources }: Props) {
  const [open, setOpen] = useState(false);

  if (!sources || sources.length === 0) return null;

  return (
    <div className="mt-2">
      <button
        onClick={() => setOpen((v) => !v)}
        className="flex items-center gap-1.5 text-xs text-accent hover:text-accent-hover transition-colors"
      >
        <span className="text-[10px]">{open ? "▾" : "▸"}</span>
        <span>{sources.length} nguồn trích dẫn</span>
        <span className="text-muted">— nhấn để xem</span>
      </button>

      {open && (
        <div className="mt-2 space-y-2">
          {sources.map((src, i) => (
            <div key={i} className="bg-bg-card border border-border rounded-xl p-3 text-xs">
              {/* Header row */}
              <div className="flex items-start justify-between gap-2 mb-2">
                <div className="flex items-center gap-2 min-w-0">
                  <span className="w-5 h-5 rounded-full bg-accent/20 text-accent border border-accent/40
                                   flex items-center justify-center font-bold text-[10px] shrink-0">
                    {i + 1}
                  </span>
                  <div className="min-w-0">
                    <p className="text-slate-300 font-medium truncate">{src.file}</p>
                    {src.slide_title && (
                      <p className="text-muted truncate">{src.slide_title}</p>
                    )}
                  </div>
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  <span className="text-muted">Slide {src.slide}</span>
                  <span className={`font-mono px-1.5 py-0.5 rounded text-[10px] ${
                    src.score > 0
                      ? "bg-green-900/40 text-green-400"
                      : src.score > -5
                      ? "bg-yellow-900/40 text-yellow-400"
                      : "bg-bg-hover text-muted"
                  }`}>
                    {src.score.toFixed(2)}
                  </span>
                </div>
              </div>

              {/* Preview */}
              <p className="text-slate-400 leading-relaxed line-clamp-3 pl-7">{src.preview}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
