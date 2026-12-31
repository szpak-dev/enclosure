import { ResourceClass, SessionOperation } from "../../client/BrowserContract";
import { sirenRegistry } from "../siren/SirenRegistry";
import { ApprovalRequestPage } from "./ApprovalRequestPage";

export function registerSecurityRenderers(): void {
  sirenRegistry.entities.register(ResourceClass.Approval, ApprovalRequestPage);
  for (const operation of Object.values(SessionOperation))
    sirenRegistry.actions.set(operation, false);
}
