import { render, screen, waitFor } from "@testing-library/react";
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

test("LaTeX delimiters become formulas, except in code", async () => {
  const { container } = render(
    <Markdown
      markdown={String.raw`Inline \(a^2\) and

\[b^2\]

Code ${"`"}\(c^2\)${"`"}`}
    />
  );

  await waitFor(() =>
    expect(container.querySelectorAll("math")).toHaveLength(2)
  );
  expect(screen.getByText(String.raw`\(c^2\)`)).toBeTruthy();
});

test("a formula may have an equals sign on a line of its own", async () => {
  const { container } = render(
    <Markdown markdown={"$$\na^2 + b^2\n=\nc^2\n$$"} />
  );

  await waitFor(() =>
    expect(container.querySelectorAll("math")).toHaveLength(1)
  );
  expect(screen.queryByRole("heading")).toBeNull();
});
