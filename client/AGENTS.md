# Structure

| Path               | Holds                                                  |
| ------------------ | ------------------------------------------------------ |
| `components/ui/`   | shadcn primitives                                      |
| `components/`      | Generic building blocks                                |
| `features/<name>/` | API calls and queries, plus `store/` for shared state  |
| `integrations/`    | External services: an interface and its implementation |
| `lib/`             | Feature-agnostic utilities                             |
| `routes/`          | TanStack Router file routes                            |

- Code used by one route stays next to it in `-components/`, `-hooks/`, `-store/` and `-utils/`. Move it up once it is shared.
- Routes are folders with a `route.tsx`. Pathless layouts start with `_`.
- Do not edit `src/routeTree.gen.ts`.

# State

- Server state: TanStack Query. Keys and `queryOptions` live with the feature.
- Client state: zustand, one store per file, with named actions.
- Decide on API errors by `ApiError.type`, never by text.

# UI

- Add components with `pnpm dlx shadcn@latest add <name>`. Base UI flavor: `render`, not `asChild`.
- Keep `components/ui/` and the theme in `index.css` as shadcn ships them.
- Theme tokens only, no raw colors. Light theme only.
- No `useMemo` or `useCallback`: the React Compiler handles it.
- Render model output only with `components/markdown.tsx`.

# Code style

- Blank line between logical blocks and before a final `return`.
- Always use curly braces.
- JSDoc only, written as reference documentation. No narration or rationale.

# Tests

- `tests/*.test.mjs`, run with `pnpm test`. Test decisions, named after behaviour.
