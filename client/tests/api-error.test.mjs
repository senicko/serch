import assert from "node:assert/strict";
import test from "node:test";

import {
  ApiError,
  getSingleFieldErrorMessage,
  isNotFoundError,
} from "../src/integrations/api/api.ts";

const createError = (problem) =>
  new ApiError({
    type: "about:blank",
    title: "Refused",
    status: 400,
    ...problem,
  });

test("only a 404 answer means that something does not exist", () => {
  assert.ok(isNotFoundError(createError({ status: 404 })));
  assert.ok(!isNotFoundError(createError({ status: 500 })));
  assert.ok(!isNotFoundError(new Error("Not Found")));
});

test("an invalid field is explained instead of the whole request", () => {
  const error = createError({
    detail: "Correct the listed fields.",
    errors: [{ detail: "Too long", pointer: "#/name" }],
  });

  assert.equal(getSingleFieldErrorMessage(error), "Too long");
});

test("without an invalid field the error message is shown", () => {
  assert.equal(
    getSingleFieldErrorMessage(createError({ detail: "Try again." })),
    "Try again."
  );
});
