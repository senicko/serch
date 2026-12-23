import { screen, waitFor, within } from "@testing-library/react";
import { expect, test } from "vitest";

import { queryClient } from "@/router";

import { openApp } from "../../support/app";
import { stubWorkspaceApi } from "../../support/workspace";

test.each([
  {
    outcome: "an open chat leads to its project",
    path: "/chats/baselines",
    title: "Baselines",
    pathAfterwards: "/projects/attention",
  },
  {
    outcome: "a chat leaves the page of another one alone",
    path: "/chats/embeddings",
    title: "Embeddings",
    pathAfterwards: "/chats/embeddings",
  },
])("deleting $outcome", async ({ path, title, pathAfterwards }) => {
  stubWorkspaceApi();
  const { user, getOpenPath } = openApp(path);

  await screen.findByRole("heading", { name: title });
  await user.click(
    await screen.findByRole("button", {
      name: "Actions for the chat Baselines",
    })
  );
  await user.click(await screen.findByRole("menuitem", { name: "Delete" }));
  const dialog = within(await screen.findByRole("alertdialog"));
  await user.click(dialog.getByRole("button", { name: "Delete" }));

  await waitFor(() => {
    expect(screen.queryByRole("alertdialog")).toBeNull();
    expect(screen.queryByRole("link", { name: "Baselines" })).toBeNull();
    expect(queryClient.isMutating()).toBe(0);
  });
  expect(getOpenPath()).toBe(pathAfterwards);
});
