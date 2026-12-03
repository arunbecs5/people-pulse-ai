import { api } from "./api";

export async function fetchAttachment(path: string): Promise<Blob> {
  return api<Blob>(path);
}

export async function downloadAttachment(path: string, fileName: string) {
  const blob = await fetchAttachment(path.includes("?") ? `${path}&download=1` : `${path}?download=1`);
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = fileName || "document";
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

export function previewKind(fileName: string, contentType: string) {
  const name = fileName.toLowerCase();
  const type = contentType.toLowerCase();
  if (type.includes("pdf") || name.endsWith(".pdf")) return "pdf";
  if (type.startsWith("image/") || /\.(png|jpe?g|gif|webp)$/.test(name)) return "image";
  if (type.startsWith("text/") || type.includes("markdown") || /\.(txt|md|csv)$/.test(name)) return "text";
  return "other";
}
