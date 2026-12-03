import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { asRows } from "../lib/demo";

export function useRows(path: string | null) {
  return useQuery({
    queryKey: [path],
    enabled: Boolean(path),
    queryFn: async () => asRows(await api<unknown>(path!)),
  });
}
