import { screen, waitFor, within } from "@testing-library/react";
import { expect, test } from "vitest";

import { answerJson, answerNoContent, answerProblem } from "../../support/api";
import { openApp } from "../../support/app";
import { stubWorkspaceApi } from "../../support/workspace";

type User = ReturnType<typeof openApp>["user"];

/** Stubs the API with the chats Baselines, Ablations, Scaling and Datasets in the project Attention. */
function stubFourChats() {
  const api = stubWorkspaceApi();
  let chats = ["Baselines", "Ablations", "Scaling", "Datasets"].map(
    (title) => ({
      id: title.toLowerCase(),
      project_id: "attention",
      title,
      created_at: "2026-12-23T12:30:00+00:00",
    })
  );

  api.answers["GET /projects/attention/chats"] = () => answerJson({ chats });

  for (const chat of chats) {
    api.answers[`GET /chats/${chat.id}`] = () => answerJson({ chat });
    api.answers[`GET /chats/${chat.id}/runs`] = () => answerJson({ runs: [] });
    api.answers[`DELETE /chats/${chat.id}`] = () => {
      chats = chats.filter(({ id }) => id !== chat.id);

      return answerNoContent();
    };
  }

  const listDeleteRequests = () =>
    api.requests
      .map(({ route }) => route)
      .filter((route) => route.startsWith("DELETE"));

  return { ...api, listDeleteRequests };
}

async function clickWithShift(user: User, title: string) {
  await user.keyboard("{Shift>}");
  await user.click(await screen.findByRole("link", { name: title }));
  await user.keyboard("{/Shift}");
}

/** Opens the first chat and selects it with the others up to another one. */
async function selectFromBaselinesTo(user: User, title: string) {
  await user.click(await screen.findByRole("link", { name: "Baselines" }));
  await clickWithShift(user, title);
}

async function askToDelete(user: User, title: string, menuItem: string) {
  await user.click(
    await screen.findByRole("button", {
      name: new RegExp(`^Actions for .*${title}$`),
    })
  );
  await user.click(await screen.findByRole("menuitem", { name: menuItem }));

  return within(await screen.findByRole("alertdialog"));
}

test("deleting one of the selected chats deletes all of them", async () => {
  const { listDeleteRequests } = stubFourChats();
  const { user } = openApp("/projects/attention");

  await selectFromBaselinesTo(user, "Scaling");
  await waitFor(() => expect(screen.getAllByRole("tab")).toHaveLength(1));
  const dialog = await askToDelete(user, "Ablations", "Delete 3 chats");
  expect(listDeleteRequests()).toEqual([]);
  await user.click(dialog.getByRole("button", { name: "Delete" }));

  await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
  expect(screen.getByRole("link", { name: "Datasets" })).toBeTruthy();
  expect(listDeleteRequests()).toEqual([
    "DELETE /chats/baselines",
    "DELETE /chats/ablations",
    "DELETE /chats/scaling",
  ]);
  expect(screen.queryAllByRole("tab")).toHaveLength(0);
});

test("deleting a chat that is not selected leaves the selected ones alone", async () => {
  const { listDeleteRequests } = stubFourChats();
  const { user } = openApp("/projects/attention");

  await selectFromBaselinesTo(user, "Ablations");
  const dialog = await askToDelete(user, "Datasets", "Delete");
  await user.click(dialog.getByRole("button", { name: "Delete" }));

  await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
  expect(listDeleteRequests()).toEqual(["DELETE /chats/datasets"]);
});

test("a range starts at the open chat and can be changed", async () => {
  stubFourChats();
  const { user, getOpenPath } = openApp("/chats/scaling");

  await waitFor(() => expect(screen.getAllByRole("tab")).toHaveLength(1));
  const openPath = getOpenPath();
  await clickWithShift(user, "Baselines");
  await clickWithShift(user, "Datasets");

  expect(
    screen.getAllByRole("button", { name: /^Actions for 2 selected chats/ })
  ).toHaveLength(2);
  expect(
    screen.getByRole("button", { name: /selected chats, including Scaling$/ })
  ).toBeTruthy();
  expect(getOpenPath()).toBe(openPath);
  expect(screen.getAllByRole("tab")).toHaveLength(1);
});

test.each([
  {
    action: "Escape",
    endSelection: (user: User) => user.keyboard("{Escape}"),
  },
  {
    action: "opening a chat",
    endSelection: (user: User) =>
      user.click(screen.getByRole("link", { name: "Ablations" })),
  },
])("$action ends the selection", async ({ endSelection }) => {
  stubFourChats();
  const { user } = openApp("/projects/attention");

  await selectFromBaselinesTo(user, "Scaling");
  expect(screen.getAllByRole("button", { name: /selected/ })).toHaveLength(3);
  await endSelection(user);

  expect(screen.queryByRole("button", { name: /selected/ })).toBeNull();
});

test("a chat that could not be deleted stays selected with the reason", async () => {
  const { answers, listDeleteRequests } = stubFourChats();
  const { user } = openApp("/projects/attention");

  answers["DELETE /chats/ablations"] = () =>
    answerProblem("/problems/internal", 500, "Try again later.");
  answers["DELETE /chats/scaling"] = answers["DELETE /chats/ablations"];
  await selectFromBaselinesTo(user, "Scaling");
  // The chat whose menu is used is deleted, but the dialog has to stay.
  const dialog = await askToDelete(user, "Baselines", "Delete 3 chats");
  await user.click(dialog.getByRole("button", { name: "Delete" }));

  expect(await dialog.findByText("Try again later.")).toBeTruthy();
  await user.click(dialog.getByRole("button", { name: "Delete" }));
  await waitFor(() => expect(listDeleteRequests()).toHaveLength(5));
  expect(listDeleteRequests().slice(3)).toEqual([
    "DELETE /chats/ablations",
    "DELETE /chats/scaling",
  ]);
  await user.click(dialog.getByRole("button", { name: "Keep" }));
  expect(
    await screen.findAllByRole("button", { name: /^Actions for 2 selected/ })
  ).toHaveLength(2);
});

test("a chat that is already gone does not count as a failure", async () => {
  const { answers } = stubFourChats();
  const { user } = openApp("/projects/attention");

  await selectFromBaselinesTo(user, "Ablations");
  await answers["DELETE /chats/baselines"]();
  answers["DELETE /chats/baselines"] = () =>
    answerProblem("/problems/chat-not-found", 404, "There is no such chat.");
  const dialog = await askToDelete(user, "Ablations", "Delete 2 chats");
  await user.click(dialog.getByRole("button", { name: "Delete" }));

  await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
  expect(screen.queryByRole("link", { name: "Baselines" })).toBeNull();
});
