# Structure

| Path               | Holds                                             |
| ------------------ | ------------------------------------------------- |
| `components/ui/`   | shadcn primitives                                 |
| `components/`      | Generic building blocks                           |
| `features/<name>/` | A self-contained slice of the app, such as `auth` |
| `hooks/`           | Hooks that shadcn primitives need                 |
| `integrations/`    | Access to external systems, one folder per system |
| `lib/`             | Feature-agnostic utilities                        |
| `routes/`          | Pages and layouts as TanStack Router file routes  |

- A feature exposes what routes need to use it from `components/`, `hooks/` and `store/`. Code about its subject lives there even if only one route uses it.
- A feature never imports from `routes/` or from another feature. Its hooks may navigate to a route.
- `features/auth/` covers logging in and out. `features/projects/` covers managing projects, their documents and their chats as items to create, list, rename and delete.
- What happens inside an open chat, such as the prompt and the rendering of answers, belongs in `features/chat/`. Create it with the first such behavior and move the message list there. Until then the list stays next to the chat route.
- Routes load data and compose features. Only the layout of a page stays next to its route, in `-components/` and `-hooks/`.
- Routes are folders with a `route.tsx`. Pathless layouts start with `_`.
- Do not edit `src/routeTree.gen.ts`.
- `integrations/api/` is our own API. The client is at its root, and each resource has a folder with `requests.ts` and `queries.ts`.
- Features and routes reach external systems only through `integrations/`.

# Naming

General rules are under Naming in the root `AGENTS.md`.

| Kind                  | Pattern                  | Example                       |
| --------------------- | ------------------------ | ----------------------------- |
| Form component        | What it submits + `Form` | `RequestLoginCodeForm`        |
| Mutation hook         | `use*Mutation`           | `useRequestLoginCodeMutation` |
| Query options         | `*QueryOptions`          | `currentUserQueryOptions`     |
| Store hook            | `use*Store`              | `usePendingLoginStore`        |
| Event handler         | `handle*`                | `handleSubmit`                |
| Problem type constant | `*_PROBLEM`              | `LOGIN_REQUIRED_PROBLEM`      |

- Component, hook and store files match their main export: `RequestLoginCodeForm` lives in `request-login-code-form.tsx`.

# State

- Server state: TanStack Query. Keys and `queryOptions` live in the `queries.ts` of the integration.
- Client state: zustand, one store per file, with named actions.
- Decide on API errors by `ApiError.type`, never by text.

# UI

- Add components with `pnpm dlx shadcn@latest add <name>`. Base UI flavor: `render`, not `asChild`.
- Keep `components/ui/` and the theme in `index.css` as shadcn ships them, except for the colors below.
- `--destructive` is burgundy.
- Surfaces use three grays. `--gray-background` is for pages and the sidebar, `--gray-secondary` for hover and quiet fills, and `--gray-primary` for the selected item and borders. Use them through tokens such as `bg-background`, `bg-accent` and `bg-selected`. Cards, menus and dialogs are white.
- Theme tokens only, no raw colors. Light theme only.
- No `useMemo` or `useCallback`: the React Compiler handles it.
- Render model output only with `components/markdown.tsx`.

# Code style

- Blank line between logical blocks and before a final `return`.
- Always use curly braces.
- In components and hooks, call every hook first, then declare derived values, then handlers. A value a later hook needs may stay above it.
- JSDoc only, written as reference documentation. No narration or rationale. General rules are under Comments in the root `AGENTS.md`.

# Tests

What to test and how is in `docs/tests.md` at the repository root. Read it first.

- `pnpm test` runs all tests once. Vitest in jsdom, with Testing Library.
- Folders mirror `src/`. A test of one module has its path: `src/lib/url.ts` → `tests/lib/url.test.ts`.
- A test of something the user does goes in its feature and is named after the action: `tests/features/projects/delete-project.test.tsx`.
- A test of redirects or of how a page loads or fails goes in `tests/routes/`.
- Helpers go in `tests/support/`.
- Use the real TanStack Query and Router. Stub only `fetch`, never our own modules or hooks.
