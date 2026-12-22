const HOOK_NAME = /^use[A-Z0-9]/;

function isHookCall({ callee }) {
  if (callee.type === "Identifier") {
    return callee.name === "use" || HOOK_NAME.test(callee.name);
  }

  if (callee.type !== "MemberExpression" || callee.computed) {
    return false;
  }

  const isReactUse =
    callee.object.type === "Identifier" &&
    callee.object.name === "React" &&
    callee.property.name === "use";

  return isReactUse || HOOK_NAME.test(callee.property.name);
}

function isDeclaration({ type }) {
  return type === "VariableDeclaration" || type === "FunctionDeclaration";
}

/** Returns the statement of the enclosing function body that holds `node`. */
function findBodyStatement(node) {
  let current = node;

  while (current.parent && !/Function/.test(current.parent.type)) {
    const { parent } = current;

    if (
      parent.type === "BlockStatement" &&
      /Function/.test(parent.parent.type)
    ) {
      return current;
    }

    current = parent;
  }

  return null;
}

function isInside(node, container) {
  return (
    node.range[0] >= container.range[0] && node.range[1] <= container.range[1]
  );
}

/**
 * Requires variables and functions of a component or hook to be declared below
 * its last hook call. A declaration may stay above when a later hook call uses
 * it, directly or through other declarations.
 */
export const hooksBeforeDerivedValues = {
  meta: {
    type: "suggestion",
    docs: {
      description: "Require hook calls to come before derived values.",
    },
    messages: {
      moveBelowHooks:
        "Move this declaration below the last hook call. No later hook uses it.",
    },
    schema: [],
  },
  create(context) {
    const hookStatementsByBody = new Map();

    const checkBody = (body, hookStatements) => {
      const lastHookIndex = body.body.findLastIndex((statement) =>
        hookStatements.has(statement)
      );
      const requiredStatements = [body.body[lastHookIndex]];

      for (const statement of body.body.slice(0, lastHookIndex).toReversed()) {
        const isRequired =
          hookStatements.has(statement) ||
          !isDeclaration(statement) ||
          context.sourceCode
            .getDeclaredVariables(statement)
            .some((variable) =>
              variable.references.some(({ identifier }) =>
                requiredStatements.some((required) =>
                  isInside(identifier, required)
                )
              )
            );

        if (isRequired) {
          requiredStatements.push(statement);
        } else {
          context.report({ node: statement, messageId: "moveBelowHooks" });
        }
      }
    };

    return {
      CallExpression(node) {
        const statement = isHookCall(node) ? findBodyStatement(node) : null;

        if (!statement) {
          return;
        }

        const body = statement.parent;
        const hookStatements = hookStatementsByBody.get(body) ?? new Set();

        hookStatements.add(statement);
        hookStatementsByBody.set(body, hookStatements);
      },
      "Program:exit"() {
        for (const [body, hookStatements] of hookStatementsByBody) {
          checkBody(body, hookStatements);
        }
      },
    };
  },
};
