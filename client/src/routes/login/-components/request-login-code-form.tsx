import { useState, type SubmitEvent } from "react";

import { Button } from "@/components/ui/button";
import {
  Field,
  FieldError,
  FieldGroup,
  FieldLabel,
} from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Spinner } from "@/components/ui/spinner";
import { INVALID_REQUEST_PROBLEM } from "@/features/auth/api";
import { ApiError } from "@/integrations/api";

import { useRequestLoginCodeMutation } from "../-hooks/use-request-login-code-mutation";

function getLoginCodeErrorMessage(error: Error) {
  return error instanceof ApiError && error.type === INVALID_REQUEST_PROBLEM
    ? "Enter a valid email address."
    : error.message;
}

/** Asks for the address to send a login code to. */
export function RequestLoginCodeForm() {
  const [email, setEmail] = useState("");
  const { mutate, error, isPending } = useRequestLoginCodeMutation();

  const handleSubmit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();

    mutate(email.trim());
  };

  return (
    <form onSubmit={handleSubmit}>
      <FieldGroup>
        <Field data-invalid={error !== null}>
          <FieldLabel htmlFor="email">Email</FieldLabel>
          <Input
            id="email"
            type="email"
            name="email"
            autoComplete="email"
            placeholder="you@example.com"
            required
            autoFocus
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            aria-invalid={error !== null}
            aria-describedby={error ? "email-error" : undefined}
          />
          {error && (
            <FieldError id="email-error">
              {getLoginCodeErrorMessage(error)}
            </FieldError>
          )}
        </Field>
        <Button type="submit" size="lg" disabled={isPending}>
          {isPending && <Spinner />}
          Send code
        </Button>
      </FieldGroup>
    </form>
  );
}
