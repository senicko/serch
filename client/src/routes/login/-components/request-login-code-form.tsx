import type { SubmitEvent } from "react";
import { useForm } from "@tanstack/react-form";

import { Button } from "@/components/ui/button";
import {
  Field,
  FieldError,
  FieldGroup,
  FieldLabel,
} from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Spinner } from "@/components/ui/spinner";
import { INVALID_REQUEST_PROBLEM } from "@/integrations/api/auth/requests";
import { ApiError } from "@/integrations/api";

import { useRequestLoginCodeMutation } from "../-hooks/use-request-login-code-mutation";

function getLoginCodeErrorMessage(error: Error) {
  return error instanceof ApiError && error.type === INVALID_REQUEST_PROBLEM
    ? "Enter a valid email address."
    : error.message;
}

/** Asks for the address to send a login code to. */
export function RequestLoginCodeForm() {
  const { mutate, error, isPending } = useRequestLoginCodeMutation();

  const form = useForm({
    defaultValues: { email: "" },
    onSubmit: ({ value }) => mutate(value.email.trim()),
  });

  const handleSubmit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    form.handleSubmit();
  };

  return (
    <form onSubmit={handleSubmit}>
      <FieldGroup>
        <form.Field name="email">
          {(field) => (
            <Field data-invalid={error !== null}>
              <FieldLabel htmlFor={field.name}>Email</FieldLabel>
              <Input
                id={field.name}
                type="email"
                name={field.name}
                autoComplete="email"
                placeholder="you@example.com"
                required
                autoFocus
                value={field.state.value}
                onBlur={field.handleBlur}
                onChange={(event) => field.handleChange(event.target.value)}
                aria-invalid={error !== null}
                aria-describedby={error ? "email-error" : undefined}
              />
              {error && (
                <FieldError id="email-error">
                  {getLoginCodeErrorMessage(error)}
                </FieldError>
              )}
            </Field>
          )}
        </form.Field>
        <Button type="submit" size="lg" disabled={isPending}>
          {isPending && <Spinner />}
          Send code
        </Button>
      </FieldGroup>
    </form>
  );
}
