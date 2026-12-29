import type { AGUIEvent } from "@ag-ui/core";
import { screen, waitFor, within } from "@testing-library/react";
import type { TabsetNode } from "react-resizable-panels";
import { expect, test } from "vitest";

import { useWorkspaceStore } from "@/features/workspace/store/use-workspace-store";
import type { TabContent } from "@/features/workspace/tabs";
import type { Chat } from "@/integrations/api/chats/requests";
import type { Run } from "@/integrations/api/runs/requests";

import { answerJson } from "../../support/api";
import { openApp } from "../../support/app";
import { createEventStream } from "../../support/run-events";
import { stubWorkspaceApi } from "../../support/workspace";

const createChat = (id: string, title: string): Chat => ({
  id,
  project_id: "attention",
  title,
  is_title_pending: false,
  created_at: "2026-12-23T12:30:00+00:00",
});

const createActiveRun = (id: string): Run => ({
  id,
  status: "running",
  error_code: null,
  created_at: "2026-12-29T12:00:00+00:00",
  messages: [{ id: `question-${id}`, role: "user", content: `Ask ${id}` }],
});

const createChatPane = (chatId: string): TabsetNode<TabContent> => ({
  type: "tabset",
  id: chatId,
  tabs: [{ id: `chat:${chatId}`, data: { kind: "chat", chatId } }],
});

/** Stubs a second chat, named Ablations, in the project Attention. */
function stubTwoChats() {
  const api = stubWorkspaceApi();
  const ablations = createChat("ablations", "Ablations");

  api.answers["GET /projects/attention/chats"] = () =>
    answerJson({ chats: [ablations, createChat("baselines", "Baselines")] });
  api.answers["GET /chats/ablations"] = () => answerJson({ chat: ablations });
  api.answers["GET /chats/ablations/runs"] = () => answerJson({ runs: [] });

  return api;
}

const listTabs = () => screen.getAllByRole("tab").map((tab) => tab.textContent);

test("a chat opens in a tab beside an open one, which keeps its question", async () => {
  stubTwoChats();
  const { user } = openApp("/chats/baselines");

  await user.type(
    await screen.findByRole("textbox", { name: "Question" }),
    "Which one?"
  );
  await user.click(await screen.findByRole("link", { name: "Ablations" }));

  await waitFor(() => expect(listTabs()).toEqual(["Baselines", "Ablations"]));

  await user.click(screen.getByRole("link", { name: "Baselines" }));

  await waitFor(() =>
    expect(screen.getByRole("textbox", { name: "Question" })).toHaveProperty(
      "value",
      "Which one?"
    )
  );
  expect(listTabs()).toHaveLength(2);
});

test("the tabs of a project are still open after a visit to another one", async () => {
  stubTwoChats();
  const { user } = openApp("/chats/baselines");

  await waitFor(() => expect(listTabs()).toEqual(["Baselines"]));
  await user.click(await screen.findByRole("link", { name: "Retrieval" }));
  expect(await screen.findByText("Nothing is open")).toBeTruthy();
  await user.click(screen.getByRole("link", { name: "Attention" }));

  await waitFor(() => expect(listTabs()).toEqual(["Baselines"]));
});

test("a new chat opens directly to the left of an open PDF", async () => {
  const { answers } = stubWorkspaceApi();

  answers["GET /documents/paper/file"] = () => new Promise(() => {});
  const { user } = openApp("/projects/attention");
  useWorkspaceStore.getState().saveLayout("attention", {
    version: 1,
    root: {
      type: "tabset",
      id: "root",
      tabs: [
        {
          id: "document:paper",
          data: { kind: "document", documentId: "paper" },
        },
      ],
    },
  });

  await user.click(
    await screen.findByRole("button", { name: "New chat in Attention" })
  );

  await waitFor(() => expect(listTabs()).toEqual(["New chat", "PDF"]));
  expect(screen.getAllByRole("tablist")).toHaveLength(2);
});

test.each([
  ["is damaged", "damaged", "Nothing is open"],
  [
    "still has the list of documents as a tab",
    {
      type: "split",
      id: "root",
      orientation: "horizontal",
      children: [
        createChatPane("baselines"),
        {
          type: "tabset",
          id: "list",
          tabs: [{ id: "documents", data: { kind: "documents" } }],
        },
      ],
    },
    "Baselines",
  ],
])("a project opens if its saved layout %s", async (_, root, shownText) => {
  stubWorkspaceApi();
  const { user } = openApp("/");

  localStorage.setItem(
    "workspaces",
    JSON.stringify({
      state: { layouts: { attention: { version: 1, root } } },
      version: 0,
    })
  );
  await useWorkspaceStore.persist.rehydrate();
  await user.click(await screen.findByRole("link", { name: "Attention" }));

  const workspace = within(await screen.findByRole("main"));
  expect(await workspace.findByText(shownText)).toBeTruthy();
  expect(workspace.queryAllByRole("tab").length).toBeLessThan(2);
});

test("two chats on the screen each follow their own run", async () => {
  const { answers } = stubTwoChats();

  for (const [chatId, runId] of [
    ["baselines", "first"],
    ["ablations", "second"],
  ]) {
    const stream = createEventStream();

    answers[`GET /chats/${chatId}/runs`] = () =>
      answerJson({ runs: [createActiveRun(runId)] });
    answers[`GET /runs/${runId}/events`] = stream.answer;
    stream.send([
      { type: "RUN_STARTED", threadId: chatId, runId },
      { type: "TEXT_MESSAGE_START", messageId: runId, role: "assistant" },
      {
        type: "TEXT_MESSAGE_CONTENT",
        messageId: runId,
        delta: `Answer ${runId}`,
      },
    ] as AGUIEvent[]);
  }

  openApp("/projects/attention");
  useWorkspaceStore.getState().saveLayout("attention", {
    version: 1,
    root: {
      type: "split",
      id: "root",
      orientation: "horizontal",
      children: [createChatPane("baselines"), createChatPane("ablations")],
    },
  });

  expect(await screen.findByText("Answer first")).toBeTruthy();
  expect(await screen.findByText("Answer second")).toBeTruthy();
});
