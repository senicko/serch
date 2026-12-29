# Check your work

Run these from `client/`.

- `pnpm format`, `pnpm lint` and `pnpm typecheck`.
- `pnpm test` runs all tests once. `pnpm test <path>` runs one file.
- `pnpm build`.

# Structure

- `components/` and `lib/` hold only code that knows nothing about a feature. `components/ui/` is for shadcn primitives.
- `hooks/` holds only hooks that shadcn primitives need. Other hooks belong to a feature or a route.
- A feature exposes what routes need to use it from `components/`, `hooks/` and `store/`. Code about its subject lives there even if only one route uses it.
- A feature never imports from `routes/` or from another feature. Its hooks may navigate to a route.
- `features/auth/` covers logging in and out. `features/projects/` covers managing projects and their chats as items to create, list, rename and delete.
- `features/documents/` covers the documents of a project: uploading, listing, deleting and viewing them.
- `features/chat/` covers what happens inside an open chat: the prompt, the live run and the rendering of answers.
- `features/workspace/` covers the panes and tabs of a project. It knows which kinds of tabs exist, but not what they show. The project route fills them.
- Open a tab with `openTab` of `useWorkspaceStore`. It also works while the project is not on the screen.
- Routes load data and compose features. Only the layout of a page stays next to its route, in `-components/` and `-hooks/`.
- Routes are folders with a `route.tsx`. Pathless layouts start with `_`.
- Do not edit `src/routeTree.gen.ts`.
- `integrations/agent/` is the AG-UI connection to a run. `integrations/api/` is our own API. The client is at its root, and each resource has a folder with `requests.ts` and `queries.ts`.
- Features and routes reach external systems only through `integrations/`.

# Naming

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

- Add components with `pnpm exec shadcn add <name>`, which uses the locked version. Do not reinstall the `shadcn` skill with `skills add`, because our copy is edited. Base UI flavor: `render`, not `asChild`.
- Keep `components/ui/` and the theme in `index.css` as shadcn ships them, except for our grays and the burgundy `--destructive`.
- Theme tokens only, such as `bg-accent` and `bg-selected`. No raw colors, and no `--gray-*` variables outside `index.css`. Light theme only.
- No `useMemo` or `useCallback`: the React Compiler handles it.
- Render model output only with `components/markdown.tsx`, and PDFs only with `components/pdf-viewer.tsx`.
- The content of a tab fills its pane and scrolls by itself. Several chats can be on the screen, so keep state per chat and create element IDs with `useId`.

# Code style

- Blank line between logical blocks and before a final `return`.
- In components and hooks, call every hook first, then declare derived values, then handlers. A value a later hook needs may stay above it.
- JSDoc is written as reference documentation, without narration or rationale. Use a `//` comment only for a reason that the code cannot show.

# Tests

- Vitest in jsdom, with Testing Library.
- Folders mirror `src/`. A test of one module has its path: `src/lib/url.ts` → `tests/lib/url.test.ts`.
- A test of something the user does goes in its feature and is named after the action: `tests/features/projects/delete-project.test.tsx`.
- A test of redirects or of how a page loads or fails goes in `tests/routes/`.
- Helpers go in `tests/support/`.
- Use the real TanStack Query and Router. Stub only `fetch`, never our own modules or hooks.
