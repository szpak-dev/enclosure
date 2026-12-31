import {
  follow,
  parse,
  submit,
  Action,
  Field,
  type Entity,
  type Href,
  type Target,
} from "@siren-js/client";
import {
  BrowserHeader,
  ClientKind,
  HttpMethod,
  HttpStatus,
  MediaType,
} from "./BrowserContract";
import { applyActionValues } from "./ActionValues";
import { sirenResponseError } from "./SirenError";

export { SirenResponseError } from "./SirenError";

export const SIREN_ACCEPT = "application/vnd.siren+json, application/json";
export type ClientScope =
  | { kind: ClientKind.Public }
  | { kind: ClientKind.SignIn; signal: AbortSignal; refresh: () => void }
  | {
      kind: ClientKind.Session;
      user: string;
      signal: AbortSignal;
      refresh: () => void;
    };

export type SirenClientOptions = {
  baseUrl?: Href;
  headers?: HeadersInit;
};

export type SirenRequestOptions = {
  headers?: HeadersInit;
  signal?: AbortSignal;
};

export type ActionExecutionResult<T extends object = object> =
  { kind: "entity"; entity: Entity<T> } | { kind: "empty" };

export class SirenClient {
  private readonly baseUrl: Href;
  private readonly headers: Headers;

  constructor(
    { baseUrl = window.location.origin, headers }: SirenClientOptions = {},
    private readonly scope: ClientScope = { kind: ClientKind.Public },
  ) {
    this.baseUrl = baseUrl;
    this.headers = new Headers();
    new Headers(headers).forEach((value, name) =>
      this.headers.set(name, value),
    );
  }

  get active(): boolean {
    return this.scope.kind === ClientKind.Public || !this.scope.signal.aborted;
  }

  async get<T extends object = object>(
    target: Target,
    options: SirenRequestOptions = {},
  ): Promise<Entity<T>> {
    this.sameOrigin(
      typeof target === "string" || target instanceof URL
        ? target
        : target.href,
    );
    const response = await follow(target, {
      baseUrl: this.baseUrl,
      requestInit: this.requestInit(options),
    });
    this.checkSession(response);
    return this.entity<T>(response);
  }

  async execute<T extends object = object>(
    action: Action,
    values: Record<string, unknown> = {},
    options: SirenRequestOptions = {},
  ): Promise<ActionExecutionResult<T>> {
    this.sameOrigin(action.href);
    const submission = Object.assign(new Action(), action, {
      fields: action.fields.map((field) => Object.assign(new Field(), field)),
    });
    applyActionValues(submission, values);
    const response = await submit(submission, {
      baseUrl: this.baseUrl,
      requestInit: this.requestInit(options),
    });

    this.checkSession(response);
    if (response.status === HttpStatus.NoContent) {
      return { kind: "empty" };
    }

    return {
      kind: "entity",
      entity: await this.entity<T>(
        response,
        action.fields.map((field) => field.name),
      ),
    };
  }

  private checkSession(response: Response): void {
    if (this.scope.kind === ClientKind.Public) return;
    this.scope.signal.throwIfAborted();
    const current = response.headers.get(BrowserHeader.Session);
    const changed =
      this.scope.kind === ClientKind.Session &&
      (response.status === HttpStatus.Unauthorized ||
        (current !== null && current !== this.scope.user));
    if (changed || response.headers.has(BrowserHeader.CsrfRefresh)) {
      this.scope.refresh();
      throw new Error("Session changed. Please review and try again.");
    }
  }

  private async entity<T extends object>(
    response: Response,
    fields: string[] = [],
  ): Promise<Entity<T>> {
    if (!response.ok) {
      throw await sirenResponseError(response, fields);
    }

    return parse<T>(response);
  }

  async session(target: string, values: Record<string, string>): Promise<void> {
    this.sameOrigin(target);
    const init = this.requestInit({});
    const headers = new Headers(init.headers);
    headers.set(BrowserHeader.ContentType, MediaType.Json);
    headers.set(BrowserHeader.Accept, MediaType.Json);
    const response = await fetch(new URL(target, this.baseUrl), {
      ...init,
      headers,
      method: HttpMethod.Post,
      body: JSON.stringify(values),
    });
    this.checkSession(response);
    if (!response.ok) throw new Error("Session update failed.");
  }

  private sameOrigin(target: Href): void {
    const url = new URL(target, this.baseUrl);
    if (url.origin !== window.location.origin || url.username || url.password)
      throw new Error("External destinations are unavailable.");
  }

  private requestInit({ headers, signal }: SirenRequestOptions): RequestInit {
    const requestHeaders = new Headers(this.headers);
    new Headers(headers).forEach((value, name) =>
      requestHeaders.set(name, value),
    );
    if (!requestHeaders.has(BrowserHeader.Accept))
      requestHeaders.set(BrowserHeader.Accept, SIREN_ACCEPT);
    if (this.scope.kind === ClientKind.Session)
      requestHeaders.set(BrowserHeader.Session, this.scope.user);
    const signals: AbortSignal[] = [];
    if (signal) signals.push(signal);
    if (this.scope.kind !== ClientKind.Public) signals.push(this.scope.signal);
    return {
      headers: requestHeaders,
      credentials: "same-origin",
      mode: "same-origin",
      redirect: "error",
      signal: AbortSignal.any(signals),
    };
  }
}
