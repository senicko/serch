import { screen, waitFor } from "@testing-library/react";
import { expect, test } from "vitest";

import type { Chat } from "@/integrations/api/chats/requests";

import { answerJson, answerProblem } from "../../support/api";
import { openApp } from "../../support/app";
import { createEventStream } from "../../support/run-events";
import { stubWorkspaceApi } from "../../support/workspace";

const QUESTION = "How do they differ?";

/** Opens a page of an app in which a chat can be started in the given project. */
function openNewChat(path: string, projectId: string) {
  const { answers, requests } = stubWorkspaceApi();
  const route = `POST /projects/${projectId}/chats`;
  const chat: Chat = {
    id: "started",
    project_id: projectId,
    title: QUESTION,
    is_title_pending: true,
    created_at: "2026-12-29T12:00:00+00:00",
  };

  const listSentQuestions = () =>
    requests
      .filter((request) => request.route === route)
      .map(({ body }) => body as { run_id: string; question: string });

  const answerStartedChat = () => {
    const runId = listSentQuestions().at(-1)?.run_id;

    answers[`GET /runs/${runId}/events`] = createEventStream().answer;
    answers["GET /chats/started"] = () => answerJson({ chat });
    answers["GET /chats/started/runs"] = () => new Promise(() => {});
    answers[`GET /projects/${projectId}/chats`] = () =>
      answerJson({ chats: [chat] });

    return answerJson({ chat }, 201);
  };

  answers[route] = answerStartedChat;

  return {
    ...openApp(path),
    answers,
    route,
    chat,
    requests,
    answerStartedChat,
    listSentQuestions,
    findQuestionInput: () =>
      screen.findByRole<HTMLTextAreaElement>("textbox", { name: "Question" }),
  };
}

const listTabs = () => screen.getAllByRole("tab").map((tab) => tab.textContent);

test("a chat is created only with its first question, which is shown at once", async () => {
  const { user, requests, listSentQuestions, getOpenPath, findQuestionInput } =
    openNewChat("/projects/attention", "retrieval");

  await user.click(
    await screen.findByRole("button", { name: "New chat in Retrieval" })
  );
  const input = await findQuestionInput();

  expect(getOpenPath()).toBe("/projects/retrieval");
  expect(listTabs()).toEqual(["New chat", "Documents"]);
  expect(requests.some(({ route }) => route.startsWith("POST"))).toBe(false);

  await user.type(input, `${QUESTION}{Enter}`);

  expect(await screen.findByText("Starting")).toBeTruthy();
  expect(listSentQuestions()).toEqual([
    { run_id: expect.any(String), question: QUESTION },
  ]);
});

test("a started chat takes the place of the new chat among the tabs", async () => {
  const { user, findQuestionInput } = openNewChat(
    "/projects/attention",
    "attention"
  );
  const newChatButton = await screen.findByRole("button", {
    name: "New chat in Attention",
  });

  await user.click(newChatButton);
  await user.click(await screen.findByRole("link", { name: "Baselines" }));
  await waitFor(() =>
    expect(listTabs()).toEqual(["New chat", "Baselines", "Documents"])
  );
  await user.click(screen.getByRole("tab", { name: "New chat" }));
  await user.type(await findQuestionInput(), `${QUESTION}{Enter}`);

  await waitFor(() =>
    expect(listTabs()).toEqual([QUESTION, "Baselines", "Documents"])
  );
});

test("asking for a new chat again returns to the question that was not sent", async () => {
  const { user, findQuestionInput } = openNewChat(
    "/projects/attention",
    "attention"
  );
  const newChatButton = await screen.findByRole("button", {
    name: "New chat in Attention",
  });

  await user.click(newChatButton);
  await user.type(await findQuestionInput(), QUESTION);
  await user.click(await screen.findByRole("link", { name: "Baselines" }));
  await waitFor(async () => expect((await findQuestionInput()).value).toBe(""));
  await user.click(newChatButton);

  await waitFor(async () =>
    expect((await findQuestionInput()).value).toBe(QUESTION)
  );
  expect(listTabs()).toEqual(["New chat", "Baselines", "Documents"]);
});

test("choosing another project keeps the question", async () => {
  const { user, listSentQuestions, findQuestionInput } = openNewChat(
    "/",
    "retrieval"
  );

  await user.type(await findQuestionInput(), QUESTION);
  await user.click(screen.getByRole("button", { name: "Project: Attention" }));
  await user.click(
    await screen.findByRole("menuitemradio", { name: "Retrieval" })
  );
  await screen.findByRole("button", { name: "Project: Retrieval" });
  await user.type(await findQuestionInput(), "{Enter}");

  await waitFor(() => expect(listSentQuestions()).toHaveLength(1));
  expect(listSentQuestions()[0].question).toBe(QUESTION);
});

test("a question that failed stays in the box and can be sent again without a second chat", async () => {
  const {
    user,
    answers,
    route,
    answerStartedChat,
    listSentQuestions,
    findQuestionInput,
  } = openNewChat("/", "attention");
  const input = await findQuestionInput();

  answers[route] = () => answerProblem("/problems/internal", 500, "Try again.");
  await user.type(input, `${QUESTION}{Enter}`);

  expect(await screen.findByText("Try again.")).toBeTruthy();
  expect(input.value).toBe(QUESTION);

  answers[route] = answerStartedChat;
  await user.type(input, "{Enter}");
  await screen.findByText("Starting");

  const [first, second] = listSentQuestions();

  expect(second).toEqual(first);
});

test("the generated title replaces the question in the sidebar and the tab", async () => {
  const { user, answers, chat, findQuestionInput } = openNewChat(
    "/",
    "attention"
  );

  await user.type(await findQuestionInput(), `${QUESTION}{Enter}`);
  expect(await screen.findByRole("link", { name: QUESTION })).toBeTruthy();

  const titledChat = {
    ...chat,
    title: "Baseline differences",
    is_title_pending: false,
  };

  answers["GET /chats/started"] = () => answerJson({ chat: titledChat });
  answers["GET /projects/attention/chats"] = () =>
    answerJson({ chats: [titledChat] });

  expect(
    await screen.findByRole("link", { name: "Baseline differences" })
  ).toBeTruthy();
  expect(
    await screen.findByRole("tab", { name: /Baseline differences/ })
  ).toBeTruthy();
});
