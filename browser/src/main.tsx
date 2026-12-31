import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { browserShell } from "./client/BrowserContract";
import { registerSecurityRenderers } from "./ui/security/registerSecurityRenderers";
import { App } from "./app/App";
import { AppProviders } from "./app/providers/AppProviders";
import { SessionProvider } from "./app/providers/SessionProvider";
import { registerDiagramRenderer } from "./ui/diagram/registerDiagramRenderer";
import { registerProjectRenderers } from "./ui/project/registerProjectRenderers";
import { registerScaffoldingRenderers } from "./ui/scaffolding/registerScaffoldingRenderers";
import { registerRecordRenderers } from "./ui/records/registerRecordRenderers";
import { registerLanguageRenderers } from "./ui/language/registerLanguageRenderers";
import "@mantine/core/styles.css";
import "@mantine/notifications/styles.css";
import "./styles.css";

registerSecurityRenderers();
registerDiagramRenderer();
registerProjectRenderers();
registerScaffoldingRenderers();
registerRecordRenderers();
registerLanguageRenderers();

const root = document.querySelector<HTMLDivElement>("#app");

if (!root) {
  throw new Error("The Siren Browser needs an #app element.");
}

const shell = browserShell.parse(root.dataset);
createRoot(root).render(
  <StrictMode>
    <AppProviders>
      <SessionProvider shell={shell}>
        <App rootTarget={shell.sirenRoot} />
      </SessionProvider>
    </AppProviders>
  </StrictMode>,
);
