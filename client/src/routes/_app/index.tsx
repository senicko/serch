import { createFileRoute } from "@tanstack/react-router";

import { Markdown } from "@/components/markdown";

export const Route = createFileRoute("/_app/")({
  component: HomePage,
});

const WELCOME = `
# Welcome to serch

You are logged in. **Projects and chats** will appear here once they are built.

Answers will be rendered from Markdown, like this page:

- lists, tables and [links](https://commonmark.org)
- inline math such as $s = q \\cdot d$

| Step | What happens |
| --- | --- |
| Upload | Papers are split into chunks |
| Ask | Agents search them and cite sources |

\`\`\`python
def score(query: list[float], chunk: list[float]) -> float:
    return sum(q * c for q, c in zip(query, chunk, strict=True))
\`\`\`
`;

function HomePage() {
  return (
    <main className="mx-auto w-full max-w-2xl px-6 py-8">
      <Markdown markdown={WELCOME} />
    </main>
  );
}
