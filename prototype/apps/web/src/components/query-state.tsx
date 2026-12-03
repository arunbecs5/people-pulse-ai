import { ReactNode } from "react";
import { ApiError } from "../lib/api";
import { ErrorNote, Skeleton } from "./ui";

export function QueryState({ query, children }: { query: { isLoading: boolean; isError: boolean; error: unknown; data?: unknown }; children: ReactNode }) {
  if (query.isLoading) return <Skeleton />;
  if (query.isError) return <ErrorNote message={query.error instanceof ApiError ? query.error.message : "This module could not be loaded. Start the matching service."} />;
  return <>{children}</>;
}
