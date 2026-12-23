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
    expect(screen.queryByRole("button", { name: "Attention" })).toBeNull();
    expect(queryClient.isMutating()).toBe(0);
  });
}

test.each([
  ["/projects/attention", "Attention"],
  ["/chats/baselines", "Baselines"],
])(
  "deleting a project while its page %s is open leads to the start page",
  async (path, title) => {
    stubWorkspaceApi();
    const { user, getOpenPath } = openApp(path);

    await screen.findByRole("heading", { name: title });
    await deleteAttention(user);

    expect(getOpenPath()).toBe("/");
  }
);

test.each([
  ["/projects/retrieval", "Retrieval"],
  ["/chats/embeddings", "Embeddings"],
])(
  "deleting a project leaves the page %s of another project alone",
  async (path, title) => {
    stubWorkspaceApi();
    const { user, getOpenPath } = openApp(path);

    await screen.findByRole("heading", { name: title });
    await deleteAttention(user);

    expect(getOpenPath()).toBe(path);
  }
);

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
