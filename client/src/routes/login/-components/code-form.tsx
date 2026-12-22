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
import { usePendingLogin } from "../-store/use-pending-login";

import { useLogIn } from "../-hooks/use-log-in";
import { useRequestCode } from "../-hooks/use-request-code";

const CODE_LENGTH = 6;

interface CodeFormProps {
  email: string;
  loginId: string;
}

/** Asks for the emailed code and submits it once every digit is entered. */
export function CodeForm({ email, loginId }: CodeFormProps) {
  const [code, setCode] = useState("");
  const clear = usePendingLogin((state) => state.clear);
  const login = useLogIn(loginId);
  const resend = useRequestCode();

  const busy = login.isPending || resend.isPending;
  const error = resend.error ?? login.error;
  const resent = resend.isSuccess && !error;

  const sendNewCode = () => {
    resend.mutate(email, {
      onSuccess: () => {
        setCode("");
        login.reset();
      },
    });
  };

  const logIn = (value: string) => {
    if (busy || value.length < CODE_LENGTH) {
      return;
    }

    login.mutate(value, { onError: () => setCode("") });
  };

  const submit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();

    logIn(code);
  };

  return (
    <form onSubmit={submit}>
      <FieldGroup>
        <Field data-invalid={error !== null}>
          <FieldLabel htmlFor="code">Login code</FieldLabel>
          <InputOTP
            id="code"
            name="code"
            maxLength={CODE_LENGTH}
            pattern={REGEXP_ONLY_DIGITS}
            autoFocus
            value={code}
            onChange={setCode}
            onComplete={logIn}
            readOnly={busy}
            aria-invalid={error !== null}
            aria-describedby={error ? "code-error" : undefined}
          >
            <InputOTPGroup className="w-full">
              {Array.from({ length: CODE_LENGTH }, (_, index) => (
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
          {resent && (
            <FieldDescription role="status">New code sent.</FieldDescription>
          )}
        </Field>
        <Button
          type="submit"
          size="lg"
          disabled={busy || code.length < CODE_LENGTH}
        >
          {login.isPending && <Spinner />}
          Log in
        </Button>
        <div className="flex justify-between">
          <Button
            variant="link"
            size="sm"
            className="px-0"
            disabled={busy}
            onClick={clear}
          >
            Use another email
          </Button>
          <Button
            variant="link"
            size="sm"
            className="px-0"
            disabled={busy}
            onClick={sendNewCode}
          >
            {resend.isPending && <Spinner />}
            Send a new code
          </Button>
        </div>
      </FieldGroup>
    </form>
  );
}
