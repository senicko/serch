import { screen } from "@testing-library/react";
import { expect, test } from "vitest";

import type { Run } from "@/integrations/api/runs/requests";

import { answerJson, answerProblem } from "../../support/api";
import { openApp } from "../../support/app";
import {
  createEventStream,
  readRecordedEvents,
} from "../../support/run-events";
import { stubWorkspaceApi } from "../../support/workspace";

const DOCUMENT_ID = "0197b5a0-0000-7000-8000-0000a1b2c3d4";
const CHUNK_ID = `${DOCUMENT_ID}-4`;
const GET_FILE = `GET /documents/${DOCUMENT_ID}/file`;

const QUESTION = {
  id: "question",
  role: "user",
  content: "What is attention?",
} as const;

const COMPLETED_RUN: Run = {
  id: "run",
  status: "completed",
  error_code: null,
  created_at: "2026-12-28T12:00:00+00:00",
  messages: [
    QUESTION,
    {
      id: "answer",
      role: "assistant",
      content: "It weighs the input [a1b2c3d4-4], quickly [a1b2c3d4-9].",
      metadata: { "serch.citations": [CHUNK_ID] },
    },
  ],
};

/** Opens a chat with one run, whose citation leads to a chunk of a paper. */
function openChat(run: Run) {
  const api = stubWorkspaceApi();

  api.answers["GET /chats/baselines/runs"] = () => answerJson({ runs: [run] });
  api.answers[`GET /chunks/${CHUNK_ID}`] = () =>
    answerJson({
      chunk: {
        id: CHUNK_ID,
        document_id: DOCUMENT_ID,
        file_name: "attention.pdf",
        headings: ["3 Method", "3.2 Attention"],
        text: "Attention weighs the input.",
        regions: [
          { page_number: 4, left: 0.1, top: 0.8, right: 0.9, bottom: 0.9 },
          { page_number: 5, left: 0.1, top: 0.1, right: 0.9, bottom: 0.2 },
        ],
      },
    });
  api.answers[GET_FILE] = () =>
    answerJson({ url: "https://storage.example.com/serch/paper.pdf?sig=1" });

  const { user } = openApp("/chats/baselines");

  return { ...api, user };
}

test("a citation opens its place, and the text if the PDF cannot be shown", async () => {
  const { user, answers, requests } = openChat(COMPLETED_RUN);
  answers["GET /serch/paper.pdf"] = () => new Response(null, { status: 403 });

  const [citation, ...others] = await screen.findAllByRole("link", {
    name: /^\[\d\]$/,
  });
  expect(citation.textContent).toBe("[1]");
  expect(others).toEqual([]);
  expect(screen.queryByText(/a1b2c3d4/)).toBeNull();

  await user.click(citation);

  expect(await screen.findByText("Attention weighs the input.")).toBeTruthy();
  expect(
    screen.getByText("Pages 4 and 5 · 3 Method › 3.2 Attention")
  ).toBeTruthy();
  expect(requests.map(({ route }) => route)).toContain("GET /serch/paper.pdf");
  // The chat stays open beside the document.
  expect(screen.getByRole("textbox", { name: "Question" })).toBeTruthy();
});

test("a citation of a deleted document says so", async () => {
  const { user, answers } = openChat(COMPLETED_RUN);
  answers[GET_FILE] = () =>
    answerProblem("/problems/document-not-found", 404, "Not found");

  await user.click(await screen.findByRole("link", { name: "[1]" }));

  expect(await screen.findByText("This document was deleted.")).toBeTruthy();
});

test("a live answer gets its citation once the text is complete, and keeps it", async () => {
  const events = readRecordedEvents("cited");
  const end = events.findLastIndex(({ type }) => type === "TEXT_MESSAGE_END");
  const stream = createEventStream();
  const { answers } = openChat({
    ...COMPLETED_RUN,
    status: "running",
    messages: [QUESTION],
  });
  answers["GET /runs/run/events"] = stream.answer;

  stream.send(events.slice(0, end));
  expect(await screen.findByText(/^It weighs the input, quickly/)).toBeTruthy();

  stream.send(events.slice(end, end + 1));
  expect(await screen.findByRole("link", { name: "[1]" })).toBeTruthy();

  // The stored runs do not load again, so the answer has to keep the citation itself.
  answers["GET /chats/baselines/runs"] = () => new Promise(() => {});
  stream.send(events.slice(end + 1));
  stream.close();
  expect(await screen.findByRole("button", { name: "Steps" })).toBeTruthy();
  expect(screen.getByRole("link", { name: "[1]" })).toBeTruthy();
});
