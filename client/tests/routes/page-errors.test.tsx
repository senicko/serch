import { screen } from "@testing-library/react";
import { expect, test } from "vitest";

import { answerProblem } from "../support/api";
import { openApp } from "../support/app";
import { stubWorkspaceApi } from "../support/workspace";

test.each([
  ["/chats/baselines", "This chat does not exist."],
  ["/projects/attention", "This project does not exist."],
])("%s explains that it does not exist", async (path, explanation) => {
  const { answers } = stubWorkspaceApi();

  answers[`GET ${path}`] = () => answerProblem("about:blank", 404, "Not found");
  openApp(path);

  expect(await screen.findByText(explanation)).toBeTruthy();
});

test.each([
  ["/chats/baselines", "tab", /Baselines/],
  ["/projects/attention", "heading", "Attention"],
])("%s can be loaded again after a failure", async (path, role, name) => {
  const { answers } = stubWorkspaceApi();
  const answerPage = answers[`GET ${path}`];

  answers[`GET ${path}`] = () => answerProblem("about:blank", 500, "Failed");
  const { user } = openApp(path);
  const retryButton = await screen.findByRole("button", { name: "Try again" });

  expect(screen.getByText("Failed")).toBeTruthy();

  answers[`GET ${path}`] = answerPage;
  await user.click(retryButton);

  expect(await screen.findByRole(role, { name })).toBeTruthy();
});
