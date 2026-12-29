import { screen, waitFor, within } from "@testing-library/react";
import { expect, test } from "vitest";

import { answerJson, answerProblem } from "../../support/api";
import { openApp } from "../../support/app";
import { stubWorkspaceApi } from "../../support/workspace";

async function renameBaselines(
  user: ReturnType<typeof openApp>["user"],
  title: string
) {
  await user.click(
    await screen.findByRole("button", {
      name: "Actions for the chat Baselines",
    })
  );
  await user.click(await screen.findByRole("menuitem", { name: "Rename" }));

  const dialog = within(await screen.findByRole("dialog"));
  const titleInput = dialog.getByLabelText("Title");

  await user.clear(titleInput);
  await user.type(titleInput, title);
  await user.click(dialog.getByRole("button", { name: "Save" }));

  return { dialog, titleInput };
}

test("a title is saved without surrounding spaces", async () => {
  const { answers, requests } = stubWorkspaceApi();
  const { user } = openApp("/projects/attention");

  answers["PATCH /chats/baselines"] = () =>
    answerJson({ chat: { id: "baselines", project_id: "attention" } });
  await renameBaselines(user, "  Ablations ");

  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  expect(requests).toContainEqual(
    expect.objectContaining({
      route: "PATCH /chats/baselines",
      body: { title: "Ablations" },
    })
  );
});

test("a refused title stays in the field with an explanation", async () => {
  const { answers } = stubWorkspaceApi();
  const { user } = openApp("/projects/attention");

  answers["PATCH /chats/baselines"] = () =>
    answerProblem("/problems/invalid-request", 422, "Correct the fields.", [
      { pointer: "#/title", detail: "Remove the NUL character" },
    ]);
  const { dialog, titleInput } = await renameBaselines(user, "Ablations");

  expect(await dialog.findByText("Remove the NUL character")).toBeTruthy();
  expect(titleInput).toHaveProperty("value", "Ablations");
});
