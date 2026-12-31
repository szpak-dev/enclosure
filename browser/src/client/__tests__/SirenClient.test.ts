import { sirenFixtures as fixtures } from "../../../stories/SirenFixtures";
import { Action, Field } from "@siren-js/client";
import { HttpResponse, http } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, describe, expect, it } from "vitest";
import { SIREN_ACCEPT, SirenClient } from "../SirenClient";

const server = setupServer();

beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
afterEach(() => server.resetHandlers());
afterAll(() => server.close());

function field(name: string, value: unknown): Field {
  return Object.assign(new Field(), { name, type: "text", value });
}

describe("SirenClient", () => {
  it("negotiates Siren without asserting an actor identity", async () => {
    server.use(
      http.get("*/api/", ({ request }) => {
        expect(request.headers.get("Accept")).toBe(SIREN_ACCEPT);
        expect(request.headers.has("X-Actor-Id")).toBe(false);
        expect(request.headers.has("X-Actor-Type")).toBe(false);
        return HttpResponse.json(
          {
            class: ["api", "entry-point"],
            properties: { title: "Example API" },
            title: "Example API",
          },
          { headers: { "Content-Type": "application/vnd.siren+json" } },
        );
      }),
    );

    const entity = await new SirenClient({
      baseUrl: window.location.origin,
    }).get("/api/");

    expect(entity.class).toEqual(["api", "entry-point"]);
    expect(entity.title).toBe("Example API");
  });

  it("submits structured and falsy JSON values without coercion", async () => {
    server.use(
      http.post("*/api/examples", async ({ request }) => {
        expect(request.headers.get("Content-Type")).toBe("application/json");
        expect(await request.json()).toEqual({
          description: "",
          enabled: false,
          example_document: {},
          example_items: [],
          limit: 0,
        });
        return fixtures.response(204);
      }),
    );
    const action = Object.assign(new Action(), {
      fields: [
        field("description", "Existing"),
        field("enabled", true),
        field("example_document", { existing: true }),
        field("example_items", ["existing"]),
        field("limit", 10),
      ],
      href: "/api/examples",
      method: "POST",
      name: "create-example",
      type: "application/json",
    });

    const result = await new SirenClient({
      baseUrl: window.location.origin,
    }).execute(action, {
      description: "",
      enabled: false,
      example_document: {},
      example_items: [],
      limit: 0,
    });

    expect(result).toEqual({ kind: "empty" });
  });
});
