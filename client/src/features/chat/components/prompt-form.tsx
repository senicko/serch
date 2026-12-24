import { useRef, useState, type KeyboardEvent, type SubmitEvent } from "react";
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
import { useSendQuestionMutation } from "../hooks/use-send-question-mutation";

const ERROR_ID = "prompt-error";

interface PromptFormProps {
  chatId: string;
  /** The run that has to end before the next question, if there is one. */
  activeRunId: string | undefined;
  /** Starts a run and resolves once the server has accepted the question. */
  startRun: (question: string) => Promise<void>;
}

/** Asks for a question, and offers to cancel the run while one is active. */
export function PromptForm({ chatId, activeRunId, startRun }: PromptFormProps) {
  const [text, setText] = useState("");
  const formRef = useRef<HTMLFormElement>(null);
  const sendMutation = useSendQuestionMutation(chatId, startRun);
  const cancelMutation = useCancelRunMutation();

  const question = text.trim();
  const canSend =
    question !== "" && activeRunId === undefined && !sendMutation.isPending;
  const isCancelling =
    cancelMutation.variables === activeRunId &&
    (cancelMutation.isPending || cancelMutation.isSuccess);
  const error =
    sendMutation.error ??
    (activeRunId === undefined ? null : cancelMutation.error);

  const handleSubmit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();

    if (canSend) {
      sendMutation.mutate(question, { onSuccess: () => setText("") });
    }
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
      <InputGroup className="bg-card">
        <InputGroupTextarea
          aria-label="Question"
          placeholder="Ask a question"
          className="max-h-48 min-h-14"
          value={text}
          readOnly={sendMutation.isPending}
          onChange={(event) => handleChange(event.target.value)}
          onKeyDown={handleKeyDown}
          aria-invalid={sendMutation.isError}
          aria-describedby={error ? ERROR_ID : undefined}
        />
        <InputGroupAddon align="block-end" className="justify-end">
          {activeRunId === undefined ? (
            <InputGroupButton
              key="send"
              type="submit"
              variant="default"
              size="icon-sm"
              aria-label="Send"
              className="aria-disabled:opacity-50"
              disabled={!canSend}
              focusableWhenDisabled
            >
              {sendMutation.isPending ? <Spinner /> : <ArrowUpIcon />}
            </InputGroupButton>
          ) : (
            <InputGroupButton
              key="cancel"
              variant="secondary"
              size="sm"
              disabled={isCancelling}
              focusableWhenDisabled
              onClick={() => cancelMutation.mutate(activeRunId)}
            >
              <SquareIcon data-icon="inline-start" />
              {isCancelling ? "Cancelling…" : "Cancel"}
            </InputGroupButton>
          )}
        </InputGroupAddon>
      </InputGroup>
      {error && (
        <FieldError id={ERROR_ID}>
          {getSingleFieldErrorMessage(error)}
        </FieldError>
      )}
    </form>
  );
}

/** The key code of a key press that belongs to an input method. */
const COMPOSING_KEY_CODE = 229;

/**
 * Whether a key press belongs to an input method, such as Enter to accept a Japanese word.
 * Safari only tells by the key code, because it ends the composition before the key press.
 */
function isComposing({ nativeEvent }: KeyboardEvent) {
  return nativeEvent.isComposing || nativeEvent.keyCode === COMPOSING_KEY_CODE;
}
