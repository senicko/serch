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
import { INVALID_REQUEST } from "@/features/auth/api";
import { ApiError } from "@/integrations/api";

import { useRequestCode } from "../-hooks/use-request-code";

function errorMessage(error: Error) {
  return error instanceof ApiError && error.type === INVALID_REQUEST
    ? "Enter a valid email address."
    : error.message;
}

/** Asks for the address to send a login code to. */
export function EmailForm() {
  const [email, setEmail] = useState("");
  const { mutate, error, isPending } = useRequestCode();

  const submit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();

    mutate(email.trim());
  };

  return (
    <form onSubmit={submit}>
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
            <FieldError id="email-error">{errorMessage(error)}</FieldError>
          )}
        </Field>
        <Button type="submit" variant="primary" size="lg" disabled={isPending}>
          {isPending && <Spinner />}
          Send code
        </Button>
      </FieldGroup>
    </form>
  );
}
