import { screen, waitFor, within } from "@testing-library/react";
import { expect, test } from "vitest";

import { openApp } from "../../support/app";
import { stubWorkspaceApi } from "../../support/workspace";

test("deleting an open chat closes its tab", async () => {
  stubWorkspaceApi();
  const { user } = openApp("/chats/baselines");

  await waitFor(() => expect(screen.getAllByRole("tab")).toHaveLength(1));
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
  });
  expect(screen.queryAllByRole("tab")).toHaveLength(0);
});
