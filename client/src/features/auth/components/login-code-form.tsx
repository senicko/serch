import type { SubmitEvent } from "react";
import { useForm } from "@tanstack/react-form";
import { REGEXP_ONLY_DIGITS } from "input-otp";

import { Button } from "@/components/ui/button";
import {
  Field,
  FieldDescription,
  FieldError,
  FieldGroup,
  FieldLabel,
} from "@/components/ui/field";
import {
  InputOTP,
  InputOTPGroup,
  InputOTPSlot,
} from "@/components/ui/input-otp";
import { Spinner } from "@/components/ui/spinner";

import { usePendingLoginStore } from "../store/use-pending-login-store";
import { useLogInMutation } from "../hooks/use-log-in-mutation";
import { useRequestLoginCodeMutation } from "../hooks/use-request-login-code-mutation";

const LOGIN_CODE_LENGTH = 6;

interface LoginCodeFormProps {
  email: string;
  loginId: string;
}

/** Asks for the emailed code and submits it once every digit is entered. */
export function LoginCodeForm({ email, loginId }: LoginCodeFormProps) {
  const clearPendingLogin = usePendingLoginStore(
    (state) => state.clearPendingLogin
  );
  const logInMutation = useLogInMutation(loginId);
  const requestLoginCodeMutation = useRequestLoginCodeMutation();

  const form = useForm({
    defaultValues: { code: "" },
    onSubmit: ({ value }) => {
      requestLoginCodeMutation.reset();
      logInMutation.mutate(value.code, {
        onError: () => form.reset(),
      });
    },
  });

  const isBusy = logInMutation.isPending || requestLoginCodeMutation.isPending;
  const error = requestLoginCodeMutation.error ?? logInMutation.error;
  const isNewLoginCodeSent = requestLoginCodeMutation.isSuccess && !error;

  const handleResend = () => {
    requestLoginCodeMutation.mutate(email, {
      onSuccess: () => {
        form.reset();
        logInMutation.reset();
      },
    });
  };

  const handleSubmit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    form.handleSubmit();
  };

  return (
    <form onSubmit={handleSubmit}>
      <FieldGroup>
        <form.Field name="code">
          {(field) => (
            <Field data-invalid={error !== null}>
              <FieldLabel htmlFor={field.name}>Login code</FieldLabel>
              <InputOTP
                id={field.name}
                name={field.name}
                maxLength={LOGIN_CODE_LENGTH}
                pattern={REGEXP_ONLY_DIGITS}
                autoFocus
                value={field.state.value}
                onBlur={field.handleBlur}
                onChange={field.handleChange}
                onComplete={() => form.handleSubmit()}
                readOnly={isBusy}
                aria-invalid={error !== null}
                aria-describedby={error ? "code-error" : undefined}
              >
                <InputOTPGroup className="w-full">
                  {Array.from({ length: LOGIN_CODE_LENGTH }, (_, index) => (
                    <InputOTPSlot
                      key={index}
                      index={index}
                      className="h-11 flex-1 text-base"
                      aria-invalid={error !== null}
                    />
                  ))}
                </InputOTPGroup>
              </InputOTP>
              {error && (
                <FieldError id="code-error">{error.message}</FieldError>
              )}
              {isNewLoginCodeSent && (
                <FieldDescription role="status">
                  New code sent.
                </FieldDescription>
              )}
            </Field>
          )}
        </form.Field>
        <form.Subscribe
          selector={(state) => state.values.code.length === LOGIN_CODE_LENGTH}
        >
          {(isCodeComplete) => (
            <Button
              type="submit"
              size="lg"
              disabled={isBusy || !isCodeComplete}
            >
              {logInMutation.isPending && <Spinner />}
              Log in
            </Button>
          )}
        </form.Subscribe>
        <div className="flex justify-between">
          <Button
            variant="link"
            size="sm"
            className="px-0"
            disabled={isBusy}
            onClick={clearPendingLogin}
          >
            Use another email
          </Button>
          <Button
            variant="link"
            size="sm"
            className="px-0"
            disabled={isBusy}
            onClick={handleResend}
          >
            {requestLoginCodeMutation.isPending && <Spinner />}
            Send a new code
          </Button>
        </div>
      </FieldGroup>
    </form>
  );
}
