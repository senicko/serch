import assert from "node:assert/strict";
import test from "node:test";

import { ApiError } from "../src/integrations/api/api.ts";
import { createHttpApi } from "../src/integrations/api/http-api.ts";

const api = createHttpApi("https://api.example.com");

const answerWith = (t, answer) =>
  t.mock.method(globalThis, "fetch", async () => answer());

test("requests carry the session cookie and a JSON body", async (t) => {
  const fetch = answerWith(t, () => Response.json({ login_id: "1" }));

  const answer = await api.request("POST", "/auth/codes", { email: "a@b.c" });

  const [url, options] = fetch.mock.calls[0].arguments;
  assert.deepEqual(answer, { login_id: "1" });
  assert.equal(url, "https://api.example.com/auth/codes");
  assert.equal(options.credentials, "include");
  assert.equal(options.body, '{"email":"a@b.c"}');
});

test("an answer without content resolves undefined", async (t) => {
  answerWith(t, () => new Response(null, { status: 204 }));

  assert.equal(await api.request("DELETE", "/auth/session"), undefined);
});

test("a refused request rejects with its problem", async (t) => {
  const problem = {
    type: "/problems/invalid-code",
    title: "The login code is not valid",
    status: 401,
    detail: "Request a new one.",
  };

  answerWith(t, () => Response.json(problem, { status: 401 }));

  await assert.rejects(api.request("POST", "/auth/session", {}), (error) => {
    assert.ok(error instanceof ApiError);
    assert.equal(error.type, problem.type);
    assert.equal(error.status, 401);
    assert.equal(error.message, problem.detail);

    return true;
  });
});

test("network failures and foreign error pages are reported as unavailable", async (t) => {
  answerWith(t, () => {
    throw new TypeError("Failed to fetch");
  });

  await assert.rejects(api.request("GET", "/"), { type: "unavailable" });

  answerWith(t, () => new Response("<h1>Bad gateway</h1>", { status: 502 }));

  await assert.rejects(api.request("GET", "/"), {
    type: "unavailable",
    status: 502,
  });
});
