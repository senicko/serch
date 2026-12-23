import { expect, test, vi } from "vitest";

import { ApiError } from "@/integrations/api/api";
import { createHttpApi } from "@/integrations/api/http-api";

const api = createHttpApi("https://api.example.com");

const answerWith = (answer: () => Response) =>
  vi.stubGlobal("fetch", async () => answer());

test("an answer without content resolves undefined", async () => {
  answerWith(() => new Response(null, { status: 204 }));

  await expect(api.request("DELETE", "/auth/session")).resolves.toBeUndefined();
});

test("a refused request rejects with its problem", async () => {
  const problem = {
    type: "/problems/invalid-code",
    title: "The login code is not valid",
    status: 401,
    detail: "Request a new one.",
  };

  answerWith(() => Response.json(problem, { status: 401 }));

  const error = await api
    .request("POST", "/auth/session", {})
    .catch((reason: unknown) => reason);

  expect(error).toBeInstanceOf(ApiError);
  expect(error).toMatchObject({
    type: problem.type,
    status: 401,
    message: problem.detail,
  });
});

test("network failures and foreign error pages are reported as unavailable", async () => {
  answerWith(() => {
    throw new TypeError("Failed to fetch");
  });

  await expect(api.request("GET", "/")).rejects.toMatchObject({
    type: "unavailable",
  });

  answerWith(() => new Response("<h1>Bad gateway</h1>", { status: 502 }));

  await expect(api.request("GET", "/")).rejects.toMatchObject({
    type: "unavailable",
    status: 502,
  });
});

test("a JSON error that is not a problem is reported as unavailable", async () => {
  answerWith(() => Response.json({ message: "Bad gateway" }, { status: 502 }));

  await expect(api.request("GET", "/")).rejects.toMatchObject({
    type: "unavailable",
    status: 502,
  });
});
