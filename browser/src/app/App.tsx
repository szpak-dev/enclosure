import { Alert, AppShell, Button, Stack } from "@mantine/core";
import { useDisclosure } from "@mantine/hooks";
import type { Target } from "@siren-js/client";
import { useLayoutEffect, useMemo, useRef, type ReactElement } from "react";
import { ResourceClass } from "../client/BrowserContract";
import { useAccount } from "./providers/SessionProvider";
import { NotificationBell, UserMenu } from "./Inbox";
import { navigationGroups } from "../ui/siren/SirenNavigationModel";
import { SirenPage } from "../ui/siren/SirenPage";
import { SirenActionExecutionProvider } from "../ui/siren/SirenActionExecution";
import { AppFooter } from "./AppFooter";
import { AppHeader } from "./AppHeader";
import { Navigation } from "./Navigation";
import { useSirenBrowser } from "./useSirenBrowser";

export type AppProps = {
  rootTarget: string;
};

export function App({ rootTarget }: AppProps): ReactElement {
  const account = useAccount();
  const client = account.client;
  const [
    navigationOpened,
    { close: closeNavigation, toggle: toggleNavigation },
  ] = useDisclosure();
  const state = useSirenBrowser(client, rootTarget);
  const reviewer = useRef(account.canApprove);
  useLayoutEffect(() => {
    if (reviewer.current === account.canApprove) return;
    reviewer.current = account.canApprove;
    if (state.targetIsRoot) return;
    const { page } = state;
    if (
      page.kind === "loading" ||
      (page.kind === "ready" &&
        (page.entity.class.includes(ResourceClass.Approval) ||
          page.entity.class.includes(ResourceClass.Guidance) ||
          page.entity.class.includes(ResourceClass.PendingApproval)))
    )
      state.retry();
  }, [account.canApprove, state]);
  const groups = useMemo(
    () =>
      navigationGroups(
        rootTarget,
        state.root.kind === "ready"
          ? state.root.entity.links.filter((link) => {
              const target = link.href.toString();
              return (
                target !== account.inbox &&
                (account.canApprove || target !== account.approvals)
              );
            })
          : [],
      ),
    [rootTarget, state.root, account],
  );
  const follow = (target: Target) => {
    state.follow(target);
    closeNavigation();
  };

  return (
    <AppShell
      footer={{ height: 48 }}
      header={{ height: 60 }}
      navbar={{
        breakpoint: "sm",
        collapsed: { mobile: !navigationOpened },
        width: 280,
      }}
      padding="md"
    >
      <AppHeader
        controls={
          <>
            <NotificationBell follow={follow} />
            <UserMenu />
          </>
        }
        navigationOpened={navigationOpened}
        onToggleNavigation={toggleNavigation}
      />
      <Navigation groups={groups} onFollow={follow} target={state.target} />
      <AppShell.Main>
        <Stack>
          {!state.targetIsRoot && state.root.kind === "failed" && (
            <Alert color="red" role="alert" title="Navigation unavailable">
              <Stack gap="xs">
                {state.root.error.message}
                <Button onClick={state.retryRoot} size="xs" variant="light">
                  Retry navigation
                </Button>
              </Stack>
            </Alert>
          )}
          {state.page.kind === "failed" ? (
            <Alert color="red" role="alert" title="Unable to load resource">
              <Stack gap="xs">
                {state.page.error.message}
                <Button onClick={state.retry} size="xs" variant="light">
                  Retry
                </Button>
              </Stack>
            </Alert>
          ) : (
            <SirenActionExecutionProvider execute={state.execute}>
              <SirenPage
                {...(state.page.kind === "ready"
                  ? { entity: state.page.entity }
                  : {})}
                isLoading={state.page.kind === "loading"}
                onFollow={follow}
                onLoad={state.load}
                onRefresh={state.retry}
                onSubmit={state.submit}
                {...(state.root.kind === "ready"
                  ? { root: state.root.entity }
                  : {})}
              />
            </SirenActionExecutionProvider>
          )}
        </Stack>
      </AppShell.Main>
      <AppFooter />
    </AppShell>
  );
}
