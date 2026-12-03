import { ReactNode } from "react";

function renderInline(text: string): ReactNode[] {
  return text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g).map((part, index) => {
    if (part.startsWith("**") && part.endsWith("**")) {
      return <strong key={index}>{part.slice(2, -2)}</strong>;
    }
    if (part.startsWith("`") && part.endsWith("`")) {
      return <code key={index} className="rounded bg-white/80 px-1 text-[13px]">{part.slice(1, -1)}</code>;
    }
    return <span key={index}>{part}</span>;
  });
}

type Block =
  | { type: "h1"; text: string }
  | { type: "h2"; text: string }
  | { type: "p"; text: string }
  | { type: "ul"; items: string[] }
  | { type: "ol"; items: string[] }
  | { type: "space" };

function parseBlocks(markdown: string): Block[] {
  const blocks: Block[] = [];
  let list: { type: "ul" | "ol"; items: string[] } | null = null;
  const flush = () => {
    if (list) {
      blocks.push(list);
      list = null;
    }
  };
  for (const raw of markdown.replace(/\r\n/g, "\n").split("\n")) {
    const line = raw.trimEnd();
    if (!line.trim()) {
      flush();
      blocks.push({ type: "space" });
      continue;
    }
    if (line.startsWith("# ")) {
      flush();
      blocks.push({ type: "h1", text: line.slice(2).trim() });
      continue;
    }
    if (line.startsWith("## ") || line.startsWith("### ")) {
      flush();
      blocks.push({ type: "h2", text: line.replace(/^#{2,3}\s+/, "").trim() });
      continue;
    }
    const unordered = line.match(/^\s*[-*•]\s+(.+)/);
    if (unordered) {
      if (!list || list.type !== "ul") {
        flush();
        list = { type: "ul", items: [] };
      }
      list.items.push(unordered[1]);
      continue;
    }
    const ordered = line.match(/^\s*\d+[\.\)]\s+(.+)/);
    if (ordered) {
      if (!list || list.type !== "ol") {
        flush();
        list = { type: "ol", items: [] };
      }
      list.items.push(ordered[1]);
      continue;
    }
    flush();
    blocks.push({ type: "p", text: line.trim() });
  }
  flush();
  return blocks;
}

export function MarkdownBody({ markdown, className = "" }: { markdown: string; className?: string }) {
  const blocks = parseBlocks(markdown || "");
  return (
    <div className={`space-y-2 text-[14.5px] leading-6 text-ink ${className}`}>
      {blocks.map((block, index) => {
        if (block.type === "space") return <div key={index} className="h-1" />;
        if (block.type === "h1") {
          return <h2 key={index} className="text-[1.35rem] font-extrabold tracking-tight">{renderInline(block.text)}</h2>;
        }
        if (block.type === "h2") {
          return <h3 key={index} className="pt-2 text-[11px] font-bold uppercase tracking-[0.14em] text-[#5C4DFF]">{block.text}</h3>;
        }
        if (block.type === "ul" || block.type === "ol") {
          return (
            <div key={index} className="space-y-1.5">
              {block.items.map((item, itemIndex) => (
                <div key={itemIndex} className="flex gap-2 pl-1">
                  {block.type === "ol" ? (
                    <span className="mt-0.5 w-4 shrink-0 text-[11px] font-bold text-[#6D5EF6]">{itemIndex + 1}.</span>
                  ) : (
                    <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-[#6D5EF6]" />
                  )}
                  <span>{renderInline(item)}</span>
                </div>
              ))}
            </div>
          );
        }
        return <p key={index}>{renderInline(block.text)}</p>;
      })}
    </div>
  );
}
