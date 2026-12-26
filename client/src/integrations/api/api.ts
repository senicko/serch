/** An invalid value in a request body. */
export interface FieldError {
  detail: string;
  /** JSON Pointer to the value in the request body. */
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

/** A request the API refused or could not answer, with a message for the user. */
export class ApiError extends Error {
  /** Identifies the kind of problem. */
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

const NOT_FOUND = 404;

/** Whether the API answered that the requested thing does not exist. */
export function isNotFoundError(error: unknown): boolean {
  return error instanceof ApiError && error.status === NOT_FOUND;
}

/** Whether the API answered and would give the same answer again. */
export function isClientError(error: unknown): boolean {
  return error instanceof ApiError && error.status >= 400 && error.status < 500;
}

/** Returns the message to show below the only field of a form after a request has failed. */
export function getSingleFieldErrorMessage(error: Error): string {
  const fieldError = error instanceof ApiError ? error.errors.at(0) : undefined;

  return fieldError?.detail ?? error.message;
}

export type HttpMethod = "GET" | "POST" | "PUT" | "PATCH" | "DELETE";

export interface Api {
  /**
   * Sends a request with the session cookie.
   *
   * @returns The JSON answer, or undefined if it has no content.
   * @throws ApiError if the API refuses the request or cannot be reached.
   */
  request<T>(method: HttpMethod, path: string, body?: object): Promise<T>;
}
