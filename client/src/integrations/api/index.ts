import { createHttpApi } from "./http-api";

export {
  ApiError,
  getSingleFieldErrorMessage,
  isNotFoundError,
  type Api,
} from "./api";

export const api = createHttpApi(import.meta.env.VITE_API_URL);
