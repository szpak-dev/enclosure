import { http, HttpResponse } from "msw";
import { sirenFixtures } from "./SirenFixtures";
import { sessionDocument, shell, summaryDocument } from "./SessionFixtures";

const headers = { "Content-Type": "application/vnd.siren+json" };

export const sessionHandlers = [
  http.get(shell.sessionTarget, () => {
    document.cookie = `${shell.csrfCookie}=preview; Path=/; SameSite=Strict`;
    return HttpResponse.json(sessionDocument, { headers });
  }),
  http.get(shell.summaryTarget, () =>
    HttpResponse.json(summaryDocument, { headers }),
  ),
  http.get(shell.inboxTarget, () =>
    HttpResponse.json(
      {
        class: ["collection"],
        properties: { has_more: false, next_cursor: "" },
        entities: [],
        links: [],
      },
      { headers },
    ),
  ),
  http.post(shell.logoutTarget, () => sirenFixtures.response(405)),
];
