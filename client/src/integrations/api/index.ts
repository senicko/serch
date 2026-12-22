import { createHttpApi } from "./http-api";

export { ApiError, type Api } from "./api";

export const api = createHttpApi(import.meta.env.VITE_API_URL);
