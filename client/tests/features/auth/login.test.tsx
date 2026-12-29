import { screen, waitFor } from "@testing-library/react";
import { expect, test } from "vitest";

import {
  answerJson,
  answerLoginRequired,
  answerProblem,
  stubApi,
} from "../../support/api";
import { openApp } from "../../support/app";
import { USER } from "../../support/workspace";

/** Opens the login page and asks for a code, which belongs to the first login. */
async function requestLoginCode(answers: Parameters<typeof stubApi>[0] = {}) {
  const api = stubApi({
    "GET /auth/session": answerLoginRequired,
    "POST /auth/codes": () => answerJson({ login_id: "first" }, 202),
    ...answers,
  });
  const { user, getOpenPath } = openApp("/login");

  await user.type(await screen.findByLabelText("Email"), "ada@example");
  await user.click(screen.getByRole("button", { name: "Send code" }));

  return { ...api, user, getOpenPath };
}

const answerInvalidCode = () =>
  answerProblem("/problems/invalid-code", 401, "The code is wrong.");

test("a refused login code is explained and its digits are cleared", async () => {
  const { user } = await requestLoginCode({
    "POST /auth/session": answerInvalidCode,
  });
  const codeInput = await screen.findByLabelText("Login code");

  await user.type(codeInput, "123456");

  expect(await screen.findByText("The code is wrong.")).toBeTruthy();
  expect(codeInput).toHaveProperty("value", "");
});

test("a new login code is sent with its own login ID and opens the app", async () => {
  const { answers, requests, user, getOpenPath } = await requestLoginCode({
    "POST /auth/session": answerInvalidCode,
    "GET /projects": () => answerJson({ projects: [] }),
  });

  await user.type(await screen.findByLabelText("Login code"), "123456");
  await screen.findByText("The code is wrong.");

  answers["POST /auth/codes"] = () => answerJson({ login_id: "second" }, 202);
  answers["POST /auth/session"] = () => answerJson({ user: USER }, 201);
  await user.click(screen.getByRole("button", { name: "Send a new code" }));
  await screen.findByText("New code sent.");
  await user.type(screen.getByLabelText("Login code"), "654321");

  await waitFor(() => expect(getOpenPath()).toBe("/"));
  expect(requests).toContainEqual(
    expect.objectContaining({
      route: "POST /auth/session",
      body: { login_id: "second", code: "654321" },
    })
  );
});

test("a refused login code is explained even if sending a new one failed before", async () => {
  const { answers, user } = await requestLoginCode({
    "POST /auth/session": answerInvalidCode,
  });
  const codeInput = await screen.findByLabelText("Login code");

  answers["POST /auth/codes"] = () =>
    answerProblem("/problems/too-many-codes", 429, "Try again in an hour.");
  await user.click(screen.getByRole("button", { name: "Send a new code" }));
  await screen.findByText("Try again in an hour.");
  await user.type(codeInput, "123456");

  expect(await screen.findByText("The code is wrong.")).toBeTruthy();
  expect(screen.queryByText("Try again in an hour.")).toBeNull();
});

test.each([
  ["/problems/invalid-request", 422, "Enter a valid email address."],
  ["/problems/too-many-codes", 429, "Try again in an hour."],
])("%s is explained below the email field", async (type, status, message) => {
  await requestLoginCode({
    "POST /auth/codes": () =>
      answerProblem(type, status, "Try again in an hour."),
  });

  expect(await screen.findByText(message)).toBeTruthy();
});
