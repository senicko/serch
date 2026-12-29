import {
  useId,
  useRef,
  useState,
  type KeyboardEvent,
  type ReactNode,
  type SubmitEvent,
} from "react";
import type { UseMutationResult } from "@tanstack/react-query";
import { cn } from "cn";
import { ArrowUpIcon, SquareIcon } from "lucide-react";

import { FieldError } from "@/components/ui/field";
import {
  InputGroup,
  InputGroupAddon,
  InputGroupButton,
  InputGroupTextarea,
} from "@/components/ui/input-group";
import { Spinner } from "@/components/ui/spinner";
import { getSingleFieldErrorMessage } from "@/integrations/api";

import { useCancelRunMutation } from "../hooks/use-cancel-run-mutation";

interface PromptFormProps {
  /** The run that has to end before the next question, if there is one. */
  activeRunId?: string;
  /** Starts a run and succeeds once the server has accepted the question. */
  sendMutation: UseMutationResult<unknown, Error, string>;
  /** Whether the input is the main thing on the page. It is then taller and has the focus. */
  isLarge?: boolean;
  /** Controls for how the question is asked, shown below a large input. */
  options?: ReactNode;
}

/** Asks for a question, and offers to cancel the run while one is active. */
export function PromptForm({
  activeRunId,
  sendMutation,
  isLarge = false,
  options,
}: PromptFormProps) {
  const [text, setText] = useState("");
  const errorId = useId();
  const formRef = useRef<HTMLFormElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const cancelMutation = useCancelRunMutation();

  const question = text.trim();
  const canSend =
    question !== "" && activeRunId === undefined && !sendMutation.isPending;
  const isCancelRequested =
    activeRunId !== undefined && cancelMutation.variables === activeRunId;
  const isCancelling =
    isCancelRequested && (cancelMutation.isPending || cancelMutation.isSuccess);
  const error =
    sendMutation.error ?? (isCancelRequested ? cancelMutation.error : null);

  const handleSubmit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();

    if (canSend) {
      sendMutation.mutate(question, {
        onSuccess: () => {
          setText("");
          inputRef.current?.focus();
        },
      });
    }
  };

  const handleCancel = (runId: string) => {
    cancelMutation.mutate(runId);
    // The button disappears when the run ends, and the focus would be lost with it.
    inputRef.current?.focus();
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Enter" && !event.shiftKey && !isComposing(event)) {
      event.preventDefault();
      formRef.current?.requestSubmit();
    }
  };

  const handleChange = (value: string) => {
    setText(value);

    if (sendMutation.isError) {
      sendMutation.reset();
    }
  };

  return (
    <form ref={formRef} onSubmit={handleSubmit} className="flex flex-col gap-2">
      {/* A small input is as wide as its text, so the button wraps below once they do not fit in one line. */}
      <InputGroup
        className={cn("bg-card", isLarge ? "rounded-xl" : "flex-wrap")}
      >
        <InputGroupTextarea
          ref={inputRef}
          aria-label="Question"
          placeholder="Ask a question"
          rows={1}
          autoFocus={isLarge}
          className={
            isLarge
              ? "max-h-[40svh] min-h-28 px-4 pt-3.5 text-base md:text-base"
              : cn(
                  "max-h-48 min-h-0 w-auto max-w-full min-w-0 flex-auto",
                  text.includes("\n") && "basis-full"
                )
          }
          value={text}
          readOnly={sendMutation.isPending}
          onChange={(event) => handleChange(event.target.value)}
          onKeyDown={handleKeyDown}
          aria-invalid={sendMutation.isError}
          aria-describedby={error ? errorId : undefined}
        />
        <InputGroupAddon
          align={isLarge ? "block-end" : "inline-end"}
          className={
            isLarge ? "justify-between p-2" : "ml-auto p-1 has-[>button]:mr-0"
          }
        >
          {options}
          {activeRunId === undefined ? (
            <InputGroupButton
              key="send"
              type="submit"
              variant="default"
              size="icon-sm"
              aria-label="Send"
              className="ml-auto hover:bg-foreground aria-disabled:opacity-50 aria-disabled:hover:opacity-100"
              disabled={!canSend}
              focusableWhenDisabled
            >
              {sendMutation.isPending ? <Spinner /> : <ArrowUpIcon />}
            </InputGroupButton>
          ) : (
            <InputGroupButton
              key="cancel"
              variant="secondary"
              size="icon-sm"
              aria-label={isCancelling ? "Cancelling…" : "Cancel"}
              disabled={isCancelling}
              focusableWhenDisabled
              onClick={() => handleCancel(activeRunId)}
            >
              {isCancelling ? <Spinner /> : <SquareIcon />}
            </InputGroupButton>
          )}
        </InputGroupAddon>
      </InputGroup>
      {error && (
        <FieldError id={errorId}>
          {getSingleFieldErrorMessage(error)}
        </FieldError>
      )}
    </form>
  );
}

/** The key code of a key press that belongs to an input method. */
const COMPOSING_KEY_CODE = 229;

/** Whether a key press belongs to an input method, such as Enter to accept a Japanese word. */
function isComposing({ nativeEvent }: KeyboardEvent) {
  // Safari ends the composition before the key press, so only the key code still tells.
  return nativeEvent.isComposing || nativeEvent.keyCode === COMPOSING_KEY_CODE;
}
