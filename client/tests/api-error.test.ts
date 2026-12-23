import { expect, test } from "vitest";

import {
  ApiError,
  getSingleFieldErrorMessage,
  isNotFoundError,
  type ProblemDetails,
} from "@/integrations/api/api";

const createError = (problem: Partial<ProblemDetails>) =>
  new ApiError({
    type: "about:blank",
    title: "Refused",
    status: 400,
    ...problem,
  });

test("only a 404 answer means that something does not exist", () => {
  expect(isNotFoundError(createError({ status: 404 }))).toBe(true);
  expect(isNotFoundError(createError({ status: 500 }))).toBe(false);
  expect(isNotFoundError(new Error("Not Found"))).toBe(false);
});

test("an invalid field is explained instead of the whole request", () => {
  const error = createError({
    detail: "Correct the listed fields.",
    errors: [{ detail: "Too long", pointer: "#/name" }],
  });

  expect(getSingleFieldErrorMessage(error)).toBe("Too long");
});

test("without an invalid field the error message is shown", () => {
  const error = createError({ detail: "Try again." });

  expect(getSingleFieldErrorMessage(error)).toBe("Try again.");
});
