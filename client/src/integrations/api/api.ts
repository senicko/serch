/** An invalid value. The pointer is a JSON Pointer into the request body. */
export interface FieldError {
  detail: string;
  pointer: string;
}

/** Error body defined by RFC 9457. */
export interface ProblemDetails {
  type: string;
  title: string;
  status: number;
  detail?: string;
  errors?: FieldError[];
}

/** Problem type used when the API could not be reached or gave an unreadable answer. */
export const UNAVAILABLE_PROBLEM = "unavailable";

/**
 * A request the API refused or could not answer.
 * The type identifies the problem. The message is meant for the user.
 */
export class ApiError extends Error {
  readonly type: string;
  readonly status: number;
  readonly errors: FieldError[];

  constructor({ type, title, status, detail, errors = [] }: ProblemDetails) {
    super(detail ?? title);

    this.name = "ApiError";
    this.type = type;
    this.status = status;
    this.errors = errors;
  }
}

export type HttpMethod = "GET" | "POST" | "PUT" | "PATCH" | "DELETE";

export interface Api {
  /**
   * Sends a request with the session cookie and resolves the JSON answer.
   * Resolves undefined when the answer has no content. Rejects with ApiError.
   */
  request<T>(method: HttpMethod, path: string, body?: object): Promise<T>;
}
