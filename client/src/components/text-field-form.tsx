import type { SubmitEvent } from "react";
import { useForm } from "@tanstack/react-form";
import type { UseMutationResult } from "@tanstack/react-query";

import { Button } from "@/components/ui/button";
import {
  Field,
  FieldError,
  FieldGroup,
  FieldLabel,
} from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Spinner } from "@/components/ui/spinner";
import { getSingleFieldErrorMessage } from "@/integrations/api";

/** A mutation that saves one text. */
export type TextMutation = UseMutationResult<unknown, Error, string>;

interface TextFieldFormProps {
  /** Identifies the field on the page. */
  name: string;
  label: string;
  submitLabel: string;
  maxLength: number;
  defaultValue?: string;
  mutation: TextMutation;
  /** Called once the text is saved. */
  onSaved?: () => void;
}

/** Asks for one text and saves it, without surrounding spaces. */
export function TextFieldForm({
  name,
  label,
  submitLabel,
  maxLength,
  defaultValue = "",
  mutation,
  onSaved,
}: TextFieldFormProps) {
  const { mutate, error, isPending } = mutation;

  const form = useForm({
    defaultValues: { text: defaultValue },
    onSubmit: ({ value }) =>
      mutate(value.text.trim(), { onSuccess: () => onSaved?.() }),
  });

  const errorId = `${name}-error`;

  const handleSubmit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    form.handleSubmit();
  };

  return (
    <form onSubmit={handleSubmit}>
      <FieldGroup>
        <form.Field name="text">
          {(field) => (
            <Field data-invalid={error !== null}>
              <FieldLabel htmlFor={name}>{label}</FieldLabel>
              <Input
                id={name}
                name={name}
                autoComplete="off"
                required
                maxLength={maxLength}
                value={field.state.value}
                onBlur={field.handleBlur}
                onChange={(event) => field.handleChange(event.target.value)}
                aria-invalid={error !== null}
                aria-describedby={error ? errorId : undefined}
              />
              {error && (
                <FieldError id={errorId}>
                  {getSingleFieldErrorMessage(error)}
                </FieldError>
              )}
            </Field>
          )}
        </form.Field>
        <Button type="submit" disabled={isPending}>
          {isPending && <Spinner />}
          {submitLabel}
        </Button>
      </FieldGroup>
    </form>
  );
}
