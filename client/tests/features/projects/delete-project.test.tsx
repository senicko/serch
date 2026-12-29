import { screen, waitFor, within } from "@testing-library/react";
import { expect, test } from "vitest";

import { queryClient } from "@/router";

import { answerProblem } from "../../support/api";
import { openApp } from "../../support/app";
import { stubWorkspaceApi } from "../../support/workspace";

type User = ReturnType<typeof openApp>["user"];

async function askToDeleteAttention(user: User) {
  await user.click(
    await screen.findByRole("button", {
      name: "Actions for the project Attention",
    })
  );
  await user.click(await screen.findByRole("menuitem", { name: "Delete" }));

  return within(await screen.findByRole("alertdialog"));
}

async function deleteAttention(user: User) {
  const dialog = await askToDeleteAttention(user);

  await user.click(dialog.getByRole("button", { name: "Delete" }));
  await waitFor(() => {
    expect(screen.queryByRole("alertdialog")).toBeNull();
    expect(screen.queryByRole("link", { name: "Attention" })).toBeNull();
    expect(queryClient.isMutating()).toBe(0);
  });
}

test("deleting the open project leads to the start page", async () => {
  stubWorkspaceApi();
  const { user, getOpenPath } = openApp("/projects/attention");

  await screen.findByRole("heading", { name: "Attention" });
  await deleteAttention(user);

  expect(getOpenPath()).toBe("/");
});

test("deleting a project leaves the page of another one alone", async () => {
  stubWorkspaceApi();
  const { user, getOpenPath } = openApp("/projects/retrieval");

  await screen.findByRole("heading", { name: "Retrieval" });
  await deleteAttention(user);

  expect(getOpenPath()).toBe("/projects/retrieval");
});

test("nothing is deleted before the user confirms", async () => {
  const { requests } = stubWorkspaceApi();
  const { user } = openApp("/");

  const dialog = await askToDeleteAttention(user);
  await user.click(dialog.getByRole("button", { name: "Keep" }));

  await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
  expect(requests.map(({ route }) => route)).not.toContain(
    "DELETE /projects/attention"
  );
});

test("the dialog stays open and explains why deleting failed", async () => {
  const { answers } = stubWorkspaceApi();
  const { user } = openApp("/");

  answers["DELETE /projects/attention"] = () =>
    answerProblem(
      "/problems/project-has-documents",
      409,
      "Delete its documents first."
    );

  const dialog = await askToDeleteAttention(user);
  await user.click(dialog.getByRole("button", { name: "Delete" }));

  expect(await dialog.findByText("Delete its documents first.")).toBeTruthy();
});
