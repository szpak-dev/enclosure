import type { Target } from "@siren-js/client";
import { useQuery } from "@tanstack/react-query";
import type { SirenEntityProps } from "../../siren/SirenEntity";
import type { CheckResult } from "./contracts";

type CompletedCheck = { completedAt: string; result: CheckResult };

export function useWorkspaceCheck(
  project: string,
  target: Target | undefined,
  digest: string | null,
  load: SirenEntityProps["onLoad"],
) {
  const binding = typeof target === "string" ? target : target?.href.toString();
  const key = ["workspace-conformance", project, binding];
  const storageKey = JSON.stringify(key);
  async function operation(name: string) {
    const workspace = await load(binding!);
    const action = workspace.actions.find((item) => item.name === name);
    if (!action)
      throw new Error(
        "The requested conformance operation is unavailable for this workspace.",
      );
    return action;
  }
  const check = useQuery({
    queryKey: key,
    enabled: false,
    retry: false,
    gcTime: Infinity,
    initialData: (): CompletedCheck | undefined => {
      try {
        const saved = sessionStorage.getItem(storageKey);
        return saved ? JSON.parse(saved) : undefined;
      } catch {
        return undefined;
      }
    },
    queryFn: async (): Promise<CompletedCheck> => {
      const action = await operation("check_workspace_conformance");
      const response = await load(action.href);
      const check = {
        completedAt: new Date().toISOString(),
        result: response.properties as CheckResult,
      };
      try {
        sessionStorage.removeItem(storageKey);
        sessionStorage.setItem(storageKey, JSON.stringify(check));
      } catch {
        // The query cache retains the result when tab storage is unavailable or full.
      }
      return check;
    },
  });

  const saved = check.data;
  const freshness = useQuery({
    queryKey: [...key, "freshness", saved?.result.revision, saved?.completedAt],
    enabled:
      !!saved &&
      saved.result.manifest_digest === digest &&
      !check.isFetchedAfterMount,
    retry: false,
    refetchOnWindowFocus: false,
    queryFn: async () => {
      const action = await operation("read_architecture_health_findings");
      const url = new URL(action.href.toString(), window.location.origin);
      url.searchParams.set("expected_revision", saved!.result.revision);
      url.searchParams.set("offset", "0");
      url.searchParams.set("limit", "1");
      await load(url.toString());
      return true;
    },
  });
  return { check, freshness };
}
