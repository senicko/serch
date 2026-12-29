import { screen, waitFor, within } from "@testing-library/react";
import { expect, test } from "vitest";

import { answerJson, answerNoContent, answerProblem } from "../../support/api";
import { openApp } from "../../support/app";
import { stubWorkspaceApi } from "../../support/workspace";

type User = ReturnType<typeof openApp>["user"];

/** Stubs the API with the chats Baselines, Ablations and Scaling in the project Attention. */
function stubThreeChats() {
  const api = stubWorkspaceApi();
  let chats = ["Baselines", "Ablations", "Scaling"].map((title) => ({
    id: title.toLowerCase(),
    project_id: "attention",
    title,
    created_at: "2026-12-23T12:30:00+00:00",
  }));

  api.answers["GET /projects/attention/chats"] = () => answerJson({ chats });

  for (const { id } of chats) {
    api.answers[`DELETE /chats/${id}`] = () => {
      chats = chats.filter((chat) => chat.id !== id);

      return answerNoContent();
    };
  }

  const listDeletedPaths = () =>
    api.requests
      .map(({ route }) => route)
      .filter((route) => route.startsWith("DELETE"));

  return { ...api, listDeletedPaths };
}

async function selectBaselines(user: User) {
  await user.click(
    await screen.findByRole("button", {
      name: "Actions for the chat Baselines",
    })
  );
  await user.click(await screen.findByRole("menuitem", { name: "Select" }));
  await screen.findByRole("checkbox", { name: "Baselines", checked: true });
}

async function askToDelete(user: User, buttonName: string) {
  await user.click(await screen.findByRole("button", { name: buttonName }));

  return within(await screen.findByRole("alertdialog"));
}

test("all chats are deleted at once, after the user confirms", async () => {
  const { listDeletedPaths } = stubThreeChats();
  const { user } = openApp("/chats/baselines");

  await waitFor(() => expect(screen.getAllByRole("tab")).toHaveLength(2));
  await selectBaselines(user);
  await user.click(screen.getByRole("checkbox", { name: "Select all" }));
  const dialog = await askToDelete(user, "Delete 3 chats");
  expect(listDeletedPaths()).toEqual([]);
  await user.click(dialog.getByRole("button", { name: "Delete" }));

  expect(await screen.findByText("No chats yet")).toBeTruthy();
  expect(screen.getAllByRole("tab")).toHaveLength(1);
});

test("chats that are not selected are kept", async () => {
  const { listDeletedPaths } = stubThreeChats();
  const { user } = openApp("/");

  await selectBaselines(user);
  await user.click(screen.getByRole("checkbox", { name: "Scaling" }));
  const dialog = await askToDelete(user, "Delete 2 chats");
  await user.click(dialog.getByRole("button", { name: "Delete" }));

  expect(await screen.findByRole("link", { name: "Ablations" })).toBeTruthy();
  expect(screen.queryByRole("link", { name: "Baselines" })).toBeNull();
  expect(listDeletedPaths()).toEqual([
    "DELETE /chats/baselines",
    "DELETE /chats/scaling",
  ]);
});

test("a chat that could not be deleted stays selected with the reason", async () => {
  const { answers } = stubThreeChats();
  const { user } = openApp("/");

  answers["DELETE /chats/scaling"] = () =>
    answerProblem("/problems/internal", 500, "Try again later.");
  await selectBaselines(user);
  await user.click(screen.getByRole("checkbox", { name: "Select all" }));
  const dialog = await askToDelete(user, "Delete 3 chats");
  await user.click(dialog.getByRole("button", { name: "Delete" }));

  expect(await dialog.findByText("Try again later.")).toBeTruthy();
  await user.click(dialog.getByRole("button", { name: "Keep" }));
  expect(
    await screen.findByRole("checkbox", { name: "Scaling", checked: true })
  ).toBeTruthy();
  expect(screen.queryByRole("checkbox", { name: "Baselines" })).toBeNull();
});

test("a chat that is already gone does not count as a failure", async () => {
  const { answers } = stubThreeChats();
  const { user } = openApp("/");

  await selectBaselines(user);
  await user.click(screen.getByRole("checkbox", { name: "Scaling" }));
  await answers["DELETE /chats/baselines"]();
  answers["DELETE /chats/baselines"] = () =>
    answerProblem("/problems/chat-not-found", 404, "There is no such chat.");
  const dialog = await askToDelete(user, "Delete 2 chats");
  await user.click(dialog.getByRole("button", { name: "Delete" }));

  expect(await screen.findByRole("link", { name: "Ablations" })).toBeTruthy();
  expect(screen.queryByRole("alertdialog")).toBeNull();
});
