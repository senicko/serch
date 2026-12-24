import { createHttpApi } from "./http-api";

export {
  ApiError,
  getSingleFieldErrorMessage,
  isClientError,
  isNotFoundError,
  type Api,
} from "./api";

/** Where the API is reached, without a slash at the end. */
export const API_ORIGIN: string = import.meta.env.VITE_API_URL;

export const api = createHttpApi(API_ORIGIN);
