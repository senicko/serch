import { screen, waitFor } from "@testing-library/react";
import { expect, test } from "vitest";

import { openApp } from "../../support/app";
import { stubWorkspaceApi } from "../../support/workspace";

test("clicking the open project hides its chats and shows them again", async () => {
  stubWorkspaceApi();
  const { user } = openApp("/projects/attention");

  await screen.findByRole("heading", { name: "Attention" });
  await screen.findByRole("link", { name: "Baselines" });
  await user.click(screen.getByRole("link", { name: "Attention" }));
  await waitFor(() =>
    expect(screen.queryByRole("link", { name: "Baselines" })).toBeNull()
  );
  await user.click(screen.getByRole("link", { name: "Attention" }));

  expect(await screen.findByRole("link", { name: "Baselines" })).toBeTruthy();
});

test("clicking a collapsed project that is not open opens it and shows its chats", async () => {
  stubWorkspaceApi();
  const { user, getOpenPath } = openApp("/projects/attention");

  await screen.findByRole("link", { name: "Embeddings" });
  await user.click(screen.getByRole("button", { name: "Chats in Retrieval" }));
  await waitFor(() =>
    expect(screen.queryByRole("link", { name: "Embeddings" })).toBeNull()
  );
  await user.click(screen.getByRole("link", { name: "Retrieval" }));

  await screen.findByRole("heading", { name: "Retrieval" });
  expect(getOpenPath()).toBe("/projects/retrieval");
  expect(await screen.findByRole("link", { name: "Embeddings" })).toBeTruthy();
});
