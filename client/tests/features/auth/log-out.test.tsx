import { screen, waitFor } from "@testing-library/react";
import { expect, test } from "vitest";

import { answerNoContent, answerProblem } from "../../support/api";
import { openApp } from "../../support/app";
import { stubWorkspaceApi, USER } from "../../support/workspace";

test("a failed log out is explained and can be repeated from the user menu", async () => {
  const { answers } = stubWorkspaceApi();
  const { user, getOpenPath } = openApp("/");

  const logOut = async () => {
    await user.click(await screen.findByRole("button", { name: USER.email }));
    await user.click(await screen.findByRole("menuitem", { name: "Log out" }));
  };

  answers["DELETE /auth/session"] = () =>
    answerProblem("about:blank", 500, "Logging out failed.");
  await logOut();

  expect(await screen.findByText("Logging out failed.")).toBeTruthy();
  expect(getOpenPath()).toBe("/");

  answers["DELETE /auth/session"] = answerNoContent;
  await logOut();

  await waitFor(() => expect(getOpenPath()).toBe("/login"));
});
