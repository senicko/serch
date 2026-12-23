# Structure

| Path               | Holds                                               |
| ------------------ | --------------------------------------------------- |
| `components/ui/`   | shadcn primitives                                   |
| `components/`      | Generic building blocks                             |
| `features/<name>/` | UI and app behavior shared by routes, plus `store/` |
| `hooks/`           | Hooks that shadcn primitives need                   |
| `integrations/`    | Access to external systems, one folder per system   |
| `lib/`             | Feature-agnostic utilities                          |
| `routes/`          | TanStack Router file routes                         |

- Code used by one route stays next to it in `-components/`, `-hooks/`, `-store/` and `-utils/`. Move it up once it is shared.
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
- Keep `components/ui/` and the theme in `index.css` as shadcn ships them, except for `--destructive`, which is burgundy.
- Theme tokens only, no raw colors. Light theme only.
- No `useMemo` or `useCallback`: the React Compiler handles it.
- Render model output only with `components/markdown.tsx`.

# Code style

- Blank line between logical blocks and before a final `return`.
- Always use curly braces.
- In components and hooks, call every hook first, then declare derived values, then handlers. A value a later hook needs may stay above it.
- JSDoc only, written as reference documentation. No narration or rationale. General rules are under Comments in the root `AGENTS.md`.

# Tests

- `tests/*.test.mjs`, run with `pnpm test`. Test decisions, named after behaviour.
