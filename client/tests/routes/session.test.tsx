import { screen, waitFor } from "@testing-library/react";
import { expect, test } from "vitest";

import { answerLoginRequired, stubApi } from "../support/api";
import { openApp } from "../support/app";
import { stubWorkspaceApi } from "../support/workspace";

test("a logged-out visitor is sent to the login page before the app page loads", async () => {
  const { requests } = stubApi({ "GET /auth/session": answerLoginRequired });

  const { getOpenPath } = openApp("/projects/attention");

  expect(await screen.findByLabelText("Email")).toBeTruthy();
  expect(getOpenPath()).toBe("/login");
  expect(requests.map(({ route }) => route)).toEqual(["GET /auth/session"]);
});

test("a logged-in visitor to the login page is sent to the app", async () => {
  stubWorkspaceApi();

  const { getOpenPath } = openApp("/login");

  expect(await screen.findByRole("heading", { name: "New chat" })).toBeTruthy();
  expect(getOpenPath()).toBe("/");
});

test("a session that ended leads to the login page", async () => {
  const { answers } = stubWorkspaceApi();
  const { user, getOpenPath } = openApp("/projects/attention");
  const chatLink = await screen.findByRole("link", { name: "Baselines" });

  answers["GET /chats/baselines"] = answerLoginRequired;
  answers["GET /chats/baselines/runs"] = answerLoginRequired;
  await user.click(chatLink);

  expect(await screen.findByLabelText("Email")).toBeTruthy();
  await waitFor(() => expect(getOpenPath()).toBe("/login"));
});
