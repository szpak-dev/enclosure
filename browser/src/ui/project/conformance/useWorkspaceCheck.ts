import type { Target } from "@siren-js/client";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import type { SirenEntityProps } from "../../siren/SirenEntity";
import { readCheck } from "./contracts";

export function useWorkspaceCheck(
  project: string,
  load: SirenEntityProps["onLoad"],
  target?: Target,
  digest?: string,
) {
  const client = useQueryClient();
  const binding =
    typeof target === "string" ? target : (target?.href.toString() ?? "");
  const key = ["workspace-conformance", project, binding];
  const workspace = useQuery({
    queryKey: [...key, "actions"],
    enabled: !!binding,
    queryFn: () => load(binding),
    retry: false,
  });
  function operation(name: string) {
    const action = workspace.data?.actions.find((item) => item.name === name);
    if (!action)
      throw new Error(
        "The requested conformance operation is unavailable for this workspace.",
      );
    return action.href;
  }
  const latestKey = [...key, "latest"];
  const latest = useQuery({
    queryKey: latestKey,
    enabled: !!workspace.data,
    retry: false,
    refetchOnWindowFocus: false,
    queryFn: async () => {
      const response = await load(operation("get_latest_workspace_check"));
      const { completed } = response.properties as { completed?: object };
      return completed ? { completed: readCheck(completed) } : {};
    },
  });
  const check = useQuery({
    queryKey: [...key, "check"],
    enabled: false,
    retry: false,
    queryFn: async () => {
      const response = await load(operation("check_workspace_conformance"));
      const result = readCheck(response.properties);
      await client.cancelQueries({ queryKey: latestKey, exact: true });
      client.setQueryData(latestKey, { completed: result });
      return result;
    },
  });
  const completed = latest.data?.completed;
  const freshness = useQuery({
    queryKey: [
      ...key,
      "freshness",
      ...(completed ? [completed.revision, completed.checked_at] : []),
    ],
    enabled:
      !!completed &&
      (!check.isFetchedAfterMount ||
        completed.checked_at !== check.data?.checked_at) &&
      completed.manifest_digest === digest,
    retry: false,
    refetchOnWindowFocus: false,
    queryFn: async () => {
      if (!completed) throw new Error("No saved workspace check.");
      const url = new URL(
        operation("read_architecture_health_findings").toString(),
        window.location.origin,
      );
      url.searchParams.set("expected_revision", completed.revision);
      url.searchParams.set("offset", "0");
      url.searchParams.set("limit", "1");
      await load(url.toString());
      return true;
    },
  });
  return {
    check,
    completed,
    freshness,
    ready: !!workspace.data,
    restoreError: workspace.error ?? latest.error,
  };
}
