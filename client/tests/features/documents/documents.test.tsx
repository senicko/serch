import { screen, waitFor, within } from "@testing-library/react";
import { expect, test } from "vitest";

import type { ProjectDocument } from "@/integrations/api/projects/requests";

import { answerJson, answerNoContent } from "../../support/api";
import { openApp } from "../../support/app";
import { stubWorkspaceApi } from "../../support/workspace";

const PDF = new File(["%PDF-1.7"], "paper.pdf", { type: "application/pdf" });
const PDF_SHA256 =
  "86edbaa24831badfa0a8b04bb410141e2ee4182b6d0014493fe262a7a331c20b";

const DOCUMENT: ProjectDocument = {
  id: "paper",
  project_id: "attention",
  file_name: "paper.pdf",
  size_bytes: 8,
  status: "uploading",
  error_code: null,
  created_at: "2026-12-28T12:30:00+00:00",
};

const START = "POST /projects/attention/documents";
const SEND = "PUT /serch/paper.pdf";
const FINISH = "POST /documents/paper/complete";
const DELETE = "DELETE /documents/paper";

/** Stubs a project without documents and a file storage that accepts one file. */
function stubDocumentApi() {
  const api = stubWorkspaceApi();
  let documents: ProjectDocument[] = [];

  api.answers["GET /projects/attention/documents"] = () =>
    answerJson({ documents });
  api.answers[START] = () => {
    documents = [DOCUMENT];

    return answerJson({
      document: DOCUMENT,
      upload: {
        url: "https://storage.example.com/serch/paper.pdf?X-Amz-Signature=1",
        headers: { "x-amz-checksum-sha256": "checksum" },
      },
    });
  };
  api.answers[SEND] = () => new Response();
  api.answers[FINISH] = () => {
    documents = [{ ...DOCUMENT, status: "queued" }];

    return answerJson({ document: documents[0] }, 202);
  };
  api.answers[DELETE] = () => {
    documents = [];

    return answerNoContent();
  };

  const listChanges = () =>
    api.requests.filter(({ route }) => !route.startsWith("GET"));

  return { ...api, listChanges };
}

async function openDocuments() {
  const { user } = openApp("/projects/attention");

  await screen.findByLabelText("PDF file");

  return {
    user,
    chooseFile: (file: File) =>
      user.upload(screen.getByLabelText("PDF file"), file),
  };
}

test("a chosen file is described to the API, sent to the storage and queued", async () => {
  const { listChanges } = stubDocumentApi();
  const { chooseFile } = await openDocuments();

  await chooseFile(PDF);

  expect(await screen.findByText("Waiting to be read")).toBeTruthy();
  expect(listChanges()).toMatchObject([
    {
      route: START,
      body: { file_name: "paper.pdf", size_bytes: 8, sha256: PDF_SHA256 },
    },
    {
      route: SEND,
      body: PDF,
      headers: { "x-amz-checksum-sha256": "checksum" },
    },
    { route: FINISH },
  ]);
});

test("a file that the storage refuses is not reported as sent and can be sent again", async () => {
  const { answers, listChanges } = stubDocumentApi();
  const { chooseFile } = await openDocuments();

  answers[SEND] = () => new Response(null, { status: 403 });
  await chooseFile(PDF);

  expect(
    await screen.findByText("The file could not be uploaded. Try again.")
  ).toBeTruthy();
  expect(await screen.findByText("Upload not finished")).toBeTruthy();
  expect(listChanges().map(({ route }) => route)).toEqual([START, SEND]);

  answers[SEND] = () => new Response();
  await chooseFile(PDF);

  expect(await screen.findByText("Waiting to be read")).toBeTruthy();
});

test("a file that is too large is refused before anything is sent", async () => {
  const { listChanges } = stubDocumentApi();
  const { chooseFile } = await openDocuments();

  await chooseFile(
    new File([new Uint8Array(50_000_001)], "large.pdf", {
      type: "application/pdf",
    })
  );

  expect(await screen.findByText(/larger than 50 MB/)).toBeTruthy();
  expect(listChanges()).toEqual([]);
});

test("a file that the project already contains is not sent again", async () => {
  const { answers, listChanges } = stubDocumentApi();
  const { chooseFile } = await openDocuments();

  answers[START] = () =>
    answerJson({
      document: { ...DOCUMENT, file_name: "first.pdf", status: "queued" },
      upload: null,
    });
  await chooseFile(PDF);

  expect(
    await screen.findByText("This file is already in the project as first.pdf.")
  ).toBeTruthy();
  expect(listChanges().map(({ route }) => route)).toEqual([START]);
});

test("a document is deleted once the user confirms it", async () => {
  const { listChanges } = stubDocumentApi();
  const { user, chooseFile } = await openDocuments();

  await chooseFile(PDF);
  await screen.findByText("Waiting to be read");
  await user.click(
    screen.getByRole("button", { name: "Delete the document paper.pdf" })
  );

  const dialog = within(await screen.findByRole("alertdialog"));
  expect(listChanges().at(-1)?.route).toBe(FINISH);
  await user.click(dialog.getByRole("button", { name: "Delete" }));

  expect(await screen.findByText("No documents yet")).toBeTruthy();
  await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
  expect(listChanges().at(-1)?.route).toBe(DELETE);
});

test("the page follows a document until it is read", async () => {
  const { answers } = stubDocumentApi();
  let status: ProjectDocument["status"] = "processing";

  answers["GET /projects/attention/documents"] = () =>
    answerJson({ documents: [{ ...DOCUMENT, status }] });
  await openDocuments();
  expect(await screen.findByText("Reading…")).toBeTruthy();

  status = "searchable";

  await waitFor(() => expect(screen.queryByText("Reading…")).toBeNull());
  expect(screen.getByRole("button", { name: "paper.pdf" })).toBeTruthy();
});

test("a document of the list opens beside it", async () => {
  const { answers } = stubDocumentApi();

  answers["GET /projects/attention/documents"] = () =>
    answerJson({ documents: [{ ...DOCUMENT, status: "searchable" }] });
  answers["GET /documents/paper/file"] = () =>
    answerJson({ url: "https://storage.example.com/serch/paper.pdf?sig=1" });
  answers["GET /serch/paper.pdf"] = () => new Response("not a PDF");
  const { user } = await openDocuments();

  await user.click(await screen.findByRole("button", { name: "paper.pdf" }));

  expect(await screen.findByRole("tab", { name: /paper\.pdf/ })).toBeTruthy();
  expect(await screen.findByText("The PDF could not be shown.")).toBeTruthy();
  expect(screen.getByLabelText("PDF file")).toBeTruthy();
});

test("a document that could not be read says why", async () => {
  const { answers } = stubDocumentApi();

  answers["GET /projects/attention/documents"] = () =>
    answerJson({
      documents: [{ ...DOCUMENT, status: "failed", error_code: "no-text" }],
    });
  await openDocuments();

  expect(await screen.findByText(/contains only images/)).toBeTruthy();
});
