import { cell, statusTone } from "../lib/demo";
import { Badge } from "./ui";

export function Status({ value }: { value: unknown }) {
  return <Badge tone={statusTone(value) as "blue" | "green" | "amber" | "red"}>{cell(value)}</Badge>;
}
