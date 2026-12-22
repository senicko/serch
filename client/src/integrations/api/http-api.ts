import {
  ApiError,
  UNAVAILABLE_PROBLEM,
  type Api,
  type HttpMethod,
  type ProblemDetails,
} from "./api";

const NO_CONTENT = 204;

function createUnavailableError(status: number) {
  return new ApiError({
    type: UNAVAILABLE_PROBLEM,
    title: "The server is unavailable",
    status,
    detail: "The server could not be reached. Try again in a moment.",
  });
}

function isProblemDetails(value: unknown): value is ProblemDetails {
  return (
    typeof value === "object" &&
    value !== null &&
    "type" in value &&
    typeof value.type === "string" &&
    "title" in value &&
    typeof value.title === "string"
  );
}

/** Creates an Api that sends its requests to the given origin with fetch. */
export function createHttpApi(origin: string): Api {
  return {
    async request<T>(method: HttpMethod, path: string, body?: object) {
      const response = await fetch(`${origin}${path}`, {
        method,
        credentials: "include",
        headers: body && { "Content-Type": "application/json" },
        body: body && JSON.stringify(body),
      }).catch(() => {
        throw createUnavailableError(0);
      });

      if (response.status === NO_CONTENT) {
        return undefined as T;
      }

      const answer: unknown = await response.json().catch(() => {
        throw createUnavailableError(response.status);
      });

      if (!response.ok) {
        throw isProblemDetails(answer)
          ? new ApiError(answer)
          : createUnavailableError(response.status);
      }

      return answer as T;
    },
  };
}
