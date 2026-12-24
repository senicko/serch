import {
  ApiError,
  UNAVAILABLE_PROBLEM,
  type Api,
  type HttpMethod,
  type ProblemDetails,
} from "./api";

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

async function readError(response: Response) {
  const answer: unknown = await response.json().catch(() => undefined);

  return isProblemDetails(answer)
    ? new ApiError(answer)
    : createUnavailableError(response.status);
}

/**
 * Sends a request with the session cookie and resolves once the API has accepted it.
 * Rejects with ApiError, or with the reason of the signal if that ended the request.
 */
export async function fetchFromApi(
  url: string,
  options: RequestInit
): Promise<Response> {
  const response = await fetch(url, {
    ...options,
    credentials: "include",
  }).catch((error: unknown) => {
    throw options.signal?.aborted ? error : createUnavailableError(0);
  });

  if (!response.ok) {
    throw await readError(response);
  }

  return response;
}

/** Creates an Api that sends its requests to the given origin with fetch. */
export function createHttpApi(origin: string): Api {
  return {
    async request<T>(method: HttpMethod, path: string, body?: object) {
      const response = await fetchFromApi(`${origin}${path}`, {
        method,
        headers: body && { "Content-Type": "application/json" },
        body: body && JSON.stringify(body),
      });

      try {
        const content = await response.text();

        // Requests such as deleting and cancelling are answered without any content.
        return (content === "" ? undefined : JSON.parse(content)) as T;
      } catch {
        throw createUnavailableError(response.status);
      }
    },
  };
}
