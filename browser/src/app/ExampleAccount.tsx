import { useState, type ReactElement } from "react";
import { SirenClient } from "../client/SirenClient";
import { AccountProvider, type Account } from "./providers/SessionProvider";

export const summaryTarget = "/siren/notifications/summary";
export function ExampleAccount({ children }: { children: ReactElement }) {
  const [account] = useState<Account>(() => ({
    id: "example",
    username: "Example reviewer",
    summary: summaryTarget,
    inbox: new URL("/siren/notifications", window.location.origin).href,
    pageLimit: 25,
    client: new SirenClient(),
    showCollection(target) {
      return target !== this.inbox;
    },
    signOut: async () => {},
  }));
  return <AccountProvider value={account}>{children}</AccountProvider>;
}
