import test from "node:test";
import { RuleTester } from "oxlint/plugins-dev";

import { hooksBeforeDerivedValues } from "../lint/hooks-before-derived-values.js";

RuleTester.describe = (_name, run) => run();
RuleTester.it = test;

const errors = [{ messageId: "moveBelowHooks" }];

new RuleTester().run("hooks-before-derived-values", hooksBeforeDerivedValues, {
  valid: [
    {
      name: "a derived value may follow every hook",
      code: `function Form() {
        const mutation = useSave();
        const form = useForm();
        const isBusy = mutation.isPending;
        return isBusy ? null : form;
      }`,
    },
    {
      name: "a value a later hook uses may stay above it",
      code: `function Form({ user }) {
        const id = user.id;
        const key = [id];
        const query = useQuery({ queryFn: () => load(key) });
        return query.data;
      }`,
    },
    {
      name: "a hook inside a nested function does not affect its parent",
      code: `function createHook() {
        const options = {};
        return function useThing() { return useQuery(); };
      }`,
    },
  ],
  invalid: [
    {
      name: "a derived value between hooks is reported",
      code: `function Form() {
        const mutation = useSave();
        const isBusy = mutation.isPending;
        const form = useForm();
        return isBusy ? null : form;
      }`,
      errors,
    },
    {
      name: "a property with the same name is not a use of the value",
      code: `const Form = () => {
        const mutation = useSave();
        const error = mutation.error;
        const other = useStore((state) => state.error);
        return error ?? other;
      };`,
      errors,
    },
    {
      name: "a handler above a returned hook is reported",
      code: `function useThing() {
        const handleClick = () => {};
        return Route.useSearch();
      }`,
      errors,
    },
  ],
});
