import { render, screen } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { expect, test, vi } from "vitest";

import { Markdown } from "@/components/markdown";

test("only a link to a web address opens", async () => {
  const openWindow = vi.spyOn(window, "open").mockReturnValue(null);
  const user = userEvent.setup();

  render(
    <Markdown markdown="[Paper](https://example.com/paper) and [mail](mailto:ada@example.com)" />
  );

  await user.click(await screen.findByRole("link", { name: "mail" }));
  expect(openWindow).not.toHaveBeenCalled();

  await user.click(screen.getByRole("link", { name: "Paper" }));
  expect(openWindow).toHaveBeenCalledExactlyOnceWith(
    "https://example.com/paper",
    "_blank",
    "noopener,noreferrer"
  );
});
