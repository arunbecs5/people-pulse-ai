import { useEffect, useState } from "react";
import { api, ApiError } from "../lib/api";
import { downloadAttachment, previewKind } from "../lib/files";
import { Button, ErrorNote } from "./ui";

type ViewerState = { url: string; type: string; text?: string };

export function ViewResumeButton({ path, fileName, fallbackText, label = "View" }: { path: string; fileName: string; fallbackText?: string; label?: string }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button kind="secondary" onClick={() => setOpen(true)}>{label}</Button>
      {open ? <ResumeViewer path={path} fileName={fileName} fallbackText={fallbackText} onClose={() => setOpen(false)} /> : null}
    </>
  );
}

export function ResumeViewer({ path, fileName, fallbackText, onClose }: { path: string; fileName: string; fallbackText?: string; onClose: () => void }) {
  const [state, setState] = useState<ViewerState | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    let url = "";
    (async () => {
      try {
        const blob = await api<Blob>(path);
        url = URL.createObjectURL(blob);
        const type = blob.type || "";
        const kind = previewKind(fileName, type);
        const text = kind === "text" ? await blob.text() : undefined;
        setState({ url, type, text });
      } catch (err) {
        setError(err instanceof ApiError ? err.message : "Could not open the resume");
      }
    })();
    return () => {
      window.removeEventListener("keydown", onKey);
      if (url) URL.revokeObjectURL(url);
    };
  }, [path, fileName, onClose]);
  const kind = previewKind(fileName, state?.type || "");
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-[rgba(24,34,48,.35)] p-4 backdrop-blur-sm" onClick={(event) => event.target === event.currentTarget && onClose()}>
      <div role="dialog" aria-modal="true" aria-labelledby="resume-title" className="flex max-h-[92vh] w-full max-w-5xl flex-col overflow-hidden rounded-[22px] border border-line bg-white shadow-card dark:border-[#344052] dark:bg-[#1B2432]">
        <div className="flex flex-wrap items-start justify-between gap-3 border-b border-line px-5 py-4 dark:border-[#344052]">
          <div>
            <div className="text-[11px] font-bold uppercase tracking-widest text-primary">Attached resume</div>
            <h2 id="resume-title" className="mt-1 text-lg font-extrabold">{fileName}</h2>
          </div>
          <div className="flex gap-2">
            <Button kind="secondary" onClick={() => downloadAttachment(path, fileName)}>Download</Button>
            <Button kind="secondary" onClick={onClose}>Close</Button>
          </div>
        </div>
        <div className="min-h-[50vh] flex-1 overflow-auto bg-canvas p-4 dark:bg-[#151b2c]">
          {error ? <ErrorNote message={error} /> : null}
          {!error && !state ? <p className="text-sm text-muted">Opening resume…</p> : null}
          {state && kind === "pdf" ? <iframe title={fileName} src={state.url} className="h-[70vh] w-full rounded-xl bg-white" /> : null}
          {state && kind === "image" ? <img src={state.url} alt={fileName} className="mx-auto max-h-[70vh] rounded-xl" /> : null}
          {state && kind === "text" ? <pre className="whitespace-pre-wrap rounded-xl bg-white p-4 text-sm dark:bg-[#1B2432]">{state.text}</pre> : null}
          {state && kind === "other" ? (
            <div className="space-y-3">
              <p className="text-sm text-muted">This file type cannot be previewed in the browser. Download it to open locally, or read the extracted text below.</p>
              {fallbackText ? <pre className="whitespace-pre-wrap rounded-xl bg-white p-4 text-sm dark:bg-[#1B2432]">{fallbackText}</pre> : null}
            </div>
          ) : null}
        </div>
      </div>
    </div>
  );
}
