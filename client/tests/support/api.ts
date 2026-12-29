import { vi } from "vitest";

import type { FieldError } from "@/integrations/api/api";

type Answer = () => Response | Promise<Response>;

interface ApiRequest {
  /** Method and path, such as `GET /projects`. */
  route: string;
  /** The parsed JSON, or a file as it was sent. */
  body: unknown;
  headers: HeadersInit | undefined;
  /** Aborted once the client closes the connection. */
  signal: AbortSignal | null | undefined;
}

export const answerJson = (content: object, status = 200) =>
  Response.json(content, { status });

export const answerNoContent = () => new Response(null, { status: 204 });

export const answerAccepted = () => new Response(null, { status: 202 });

export const answerProblem = (
  type: string,
  status: number,
  detail: string,
  errors?: FieldError[]
) => answerJson({ type, title: "Refused", status, detail, errors }, status);

export const answerLoginRequired = () =>
  answerProblem("/problems/login-required", 401, "Log in and try again.");

/** An answer that the client waits for until the test sends it. */
export function createPendingAnswer() {
  let send: (response: Response) => void;

  const response = new Promise<Response>((resolve) => {
    send = resolve;
  });

  return {
    answer: () => response,
    send: (sent: Response) => send(sent),
  };
}

/** Replaces `fetch` with answers by route, which may be changed later. */
export function stubApi(answers: Record<string, Answer>) {
  const requests: ApiRequest[] = [];

  vi.stubGlobal("fetch", async (url: string, options: RequestInit) => {
    const route = `${options.method} ${new URL(url).pathname}`;
    const body: unknown =
      typeof options.body === "string"
        ? JSON.parse(options.body)
        : (options.body ?? undefined);

    requests.push({
      route,
      body,
      headers: options.headers,
      signal: options.signal,
    });

    return answers[route]
      ? answers[route]()
      : answerProblem("no-answer", 501, `The test has no answer for ${route}`);
  });

  return { answers, requests };
}
