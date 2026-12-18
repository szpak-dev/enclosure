import type { Target } from "@siren-js/client";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import type { SirenEntityProps } from "../../siren/SirenEntity";
import type { CheckResult } from "./contracts";

export function useWorkspaceCheck(
  project: string,
  target: Target | undefined,
  digest: string | null,
  load: SirenEntityProps["onLoad"],
) {
  const client = useQueryClient();
  const binding = typeof target === "string" ? target : target?.href.toString();
  const key = ["workspace-conformance", project, binding];
  const workspace = useQuery({
    queryKey: [...key, "actions"],
    enabled: !!binding,
    queryFn: () => load(binding!),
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
      return (response.properties as { completed: CheckResult | null })
        .completed;
    },
  });
  const check = useQuery({
    queryKey: [...key, "check"],
    enabled: false,
    retry: false,
    queryFn: async () => {
      const response = await load(operation("check_workspace_conformance"));
      const result = response.properties as CheckResult;
      await client.cancelQueries({ queryKey: latestKey, exact: true });
      client.setQueryData(latestKey, result);
      return result;
    },
  });
  const completed = latest.data ?? undefined;
  const freshness = useQuery({
    queryKey: [...key, "freshness", completed?.revision, completed?.checked_at],
    enabled:
      !!completed &&
      (!check.isFetchedAfterMount ||
        completed.checked_at !== check.data?.checked_at) &&
      completed.manifest_digest === digest,
    retry: false,
    refetchOnWindowFocus: false,
    queryFn: async () => {
      const url = new URL(
        operation("read_architecture_health_findings").toString(),
        window.location.origin,
      );
      url.searchParams.set("expected_revision", completed!.revision);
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
