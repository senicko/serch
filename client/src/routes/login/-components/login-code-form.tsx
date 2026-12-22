import { useState, type SubmitEvent } from "react";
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
import { usePendingLoginStore } from "../-store/use-pending-login-store";

import { useLogInMutation } from "../-hooks/use-log-in-mutation";
import { useRequestLoginCodeMutation } from "../-hooks/use-request-login-code-mutation";

const LOGIN_CODE_LENGTH = 6;

interface LoginCodeFormProps {
  email: string;
  loginId: string;
}

/** Asks for the emailed code and submits it once every digit is entered. */
export function LoginCodeForm({ email, loginId }: LoginCodeFormProps) {
  const [loginCode, setLoginCode] = useState("");
  const clearPendingLogin = usePendingLoginStore(
    (state) => state.clearPendingLogin
  );
  const logInMutation = useLogInMutation(loginId);
  const requestLoginCodeMutation = useRequestLoginCodeMutation();

  const busy = logInMutation.isPending || requestLoginCodeMutation.isPending;
  const error = requestLoginCodeMutation.error ?? logInMutation.error;
  const isNewLoginCodeSent = requestLoginCodeMutation.isSuccess && !error;

  const handleResend = () => {
    requestLoginCodeMutation.mutate(email, {
      onSuccess: () => {
        setLoginCode("");
        logInMutation.reset();
      },
    });
  };

  const submitLoginCode = (value: string) => {
    if (busy || value.length < LOGIN_CODE_LENGTH) {
      return;
    }

    logInMutation.mutate(value, { onError: () => setLoginCode("") });
  };

  const handleSubmit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();

    submitLoginCode(loginCode);
  };

  return (
    <form onSubmit={handleSubmit}>
      <FieldGroup>
        <Field data-invalid={error !== null}>
          <FieldLabel htmlFor="code">Login code</FieldLabel>
          <InputOTP
            id="code"
            name="code"
            maxLength={LOGIN_CODE_LENGTH}
            pattern={REGEXP_ONLY_DIGITS}
            autoFocus
            value={loginCode}
            onChange={setLoginCode}
            onComplete={submitLoginCode}
            readOnly={busy}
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
          {error && <FieldError id="code-error">{error.message}</FieldError>}
          {isNewLoginCodeSent && (
            <FieldDescription role="status">New code sent.</FieldDescription>
          )}
        </Field>
        <Button
          type="submit"
          size="lg"
          disabled={busy || loginCode.length < LOGIN_CODE_LENGTH}
        >
          {logInMutation.isPending && <Spinner />}
          Log in
        </Button>
        <div className="flex justify-between">
          <Button
            variant="link"
            size="sm"
            className="px-0"
            disabled={busy}
            onClick={clearPendingLogin}
          >
            Use another email
          </Button>
          <Button
            variant="link"
            size="sm"
            className="px-0"
            disabled={busy}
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
