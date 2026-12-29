import type { Chat } from "@/integrations/api/chats/requests";
import type { Project } from "@/integrations/api/projects/requests";

import { answerJson, answerNoContent, stubApi } from "./api";

const CREATED_AT = "2026-12-23T12:30:00+00:00";

export const USER = { id: "ada", email: "ada@example.com" };

const PROJECTS: Project[] = [
  { id: "attention", name: "Attention", created_at: CREATED_AT },
  { id: "retrieval", name: "Retrieval", created_at: CREATED_AT },
];

const CHATS: Chat[] = [
  {
    id: "baselines",
    project_id: "attention",
    title: "Baselines",
    is_title_pending: false,
    created_at: CREATED_AT,
  },
  {
    id: "embeddings",
    project_id: "retrieval",
    title: "Embeddings",
    is_title_pending: false,
    created_at: CREATED_AT,
  },
];

/**
 * Stubs the API for a logged-in user with two projects.
 * Attention contains the chat Baselines, and Retrieval contains Embeddings.
 */
export function stubWorkspaceApi() {
  let projects = PROJECTS;
  let chats = CHATS;

  const api = stubApi({
    "GET /auth/session": () => answerJson({ user: USER }),
    "GET /projects": () => answerJson({ projects }),
  });

  for (const project of PROJECTS) {
    const path = `/projects/${project.id}`;

    api.answers[`GET ${path}`] = () => answerJson({ project });
    api.answers[`GET ${path}/documents`] = () => answerJson({ documents: [] });
    api.answers[`GET ${path}/chats`] = () =>
      answerJson({
        chats: chats.filter((chat) => chat.project_id === project.id),
      });
    api.answers[`DELETE ${path}`] = () => {
      projects = projects.filter(({ id }) => id !== project.id);

      return answerNoContent();
    };
  }

  for (const chat of CHATS) {
    const path = `/chats/${chat.id}`;

    api.answers[`GET ${path}`] = () => answerJson({ chat });
    api.answers[`GET ${path}/runs`] = () => answerJson({ runs: [] });
    api.answers[`DELETE ${path}`] = () => {
      chats = chats.filter(({ id }) => id !== chat.id);

      return answerNoContent();
    };
  }

  return api;
}
