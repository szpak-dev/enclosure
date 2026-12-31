import type { Action, Entity, Target } from "@siren-js/client";
import { useCallback, useEffect, useRef, useState } from "react";
import type { SirenClient } from "../client/SirenClient";

type BrowserEntity = Entity<object>;

type ResourceState =
  | { kind: "loading"; classes: readonly string[] }
  | { kind: "ready"; entity: BrowserEntity }
  | { kind: "failed"; error: Error; classes: readonly string[] };

function error(reason: unknown, fallback: string): Error {
  return reason instanceof Error ? reason : new Error(fallback);
}

function href(target: Target): string {
  return (typeof target === "string" ? target : target.href).toString();
}

function sameTarget(left: Target, right: Target): boolean {
  return (
    new URL(href(left), window.location.origin).href ===
    new URL(href(right), window.location.origin).href
  );
}

export function useSirenBrowser(client: SirenClient, rootTarget: Target) {
  const [root, setRoot] = useState<ResourceState>({
    kind: "loading",
    classes: [],
  });
  const [resource, setResource] = useState<ResourceState>({
    kind: "loading",
    classes: [],
  });
  const requestId = useRef(0);
  const [target, setTarget] = useState<Target>(
    () => window.location.hash.slice(1) || rootTarget,
  );
  const rootRequest = useRef<{ request?: Promise<BrowserEntity> }>({});
  const targetIsRoot = sameTarget(target, rootTarget);

  const loadRoot = useCallback(
    async (refresh = false) => {
      const request = refresh
        ? client.get(rootTarget)
        : (rootRequest.current.request ?? client.get(rootTarget));
      rootRequest.current = { request };
      setRoot({ kind: "loading", classes: [] });
      try {
        const entity = await request;
        if (rootRequest.current.request === request)
          setRoot({ kind: "ready", entity });
      } catch (reason) {
        if (rootRequest.current.request !== request) return;
        rootRequest.current = {};
        setRoot({
          kind: "failed",
          classes: [],
          error: error(reason, "Unable to load the Siren entry point."),
        });
      }
    },
    [client, rootTarget],
  );

  const load = useCallback(
    (nextTarget: Target) => client.get(nextTarget),
    [client],
  );

  const loadResource = useCallback(
    async (nextTarget: Target, classes: readonly string[]): Promise<void> => {
      const id = ++requestId.current;
      setResource({ kind: "loading", classes });
      try {
        const entity = await load(nextTarget);
        if (id === requestId.current) setResource({ kind: "ready", entity });
      } catch (reason) {
        if (id === requestId.current)
          setResource({
            kind: "failed",
            classes,
            error: error(reason, "Unable to load the Siren resource."),
          });
      }
    },
    [load],
  );

  useEffect(() => {
    void loadRoot();
  }, [loadRoot]);

  useEffect(() => {
    if (targetIsRoot) {
      requestId.current++;
      setResource(root);
    }
  }, [root, targetIsRoot]);

  useEffect(() => {
    if (!targetIsRoot) void loadResource(target, []);
  }, [loadResource, target, targetIsRoot]);

  useEffect(() => {
    const onHashChange = () =>
      setTarget(window.location.hash.slice(1) || rootTarget);
    window.addEventListener("hashchange", onHashChange);
    return () => window.removeEventListener("hashchange", onHashChange);
  }, [rootTarget]);

  const follow = (nextTarget: Target) => {
    const nextHref = href(nextTarget);
    window.location.hash = nextHref;
    setTarget(nextHref);
  };

  const page = targetIsRoot && root.kind !== "ready" ? root : resource;
  const classes = page.kind === "ready" ? page.entity.class : page.classes;
  const generation = requestId.current;
  const retry = () => {
    if (!client.active || generation !== requestId.current) return;
    if (targetIsRoot) {
      void loadRoot(true);
    } else {
      void loadResource(target, classes);
    }
  };

  const submit = async (action: Action, values: Record<string, unknown>) => {
    try {
      const generation = requestId.current;
      const response = await client.execute(action, values);
      if (!client.active || generation !== requestId.current) return;
      if (response.kind === "entity") {
        setResource({ kind: "ready", entity: response.entity });
      } else if (targetIsRoot) {
        await loadRoot(true);
      } else {
        await loadResource(target, classes);
      }
    } catch (reason) {
      const submissionError = error(
        reason,
        "Unable to submit the Siren action.",
      );
      throw submissionError;
    }
  };

  return {
    page,
    classes,
    execute: (action: Action, values: Record<string, unknown>) =>
      client.execute(action, values),
    follow,
    load,
    retry,
    retryRoot: () => void loadRoot(true),
    root,
    target,
    targetIsRoot,
    submit,
  };
}
