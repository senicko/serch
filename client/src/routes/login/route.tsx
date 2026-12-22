import { createFileRoute, redirect } from "@tanstack/react-router";

import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { userQueryOptions } from "@/features/auth/queries";
import { usePendingLogin } from "@/features/auth/store/use-pending-login";

import { CodeForm } from "./-components/code-form";
import { EmailForm } from "./-components/email-form";

export const Route = createFileRoute("/login")({
  beforeLoad: async ({ context: { queryClient } }) => {
    const user = await queryClient.query({
      ...userQueryOptions(),
      staleTime: "static",
    });

    if (user) {
      throw redirect({ to: "/" });
    }
  },
  component: LoginPage,
});

function LoginPage() {
  const { email, loginId } = usePendingLogin();

  const codeSent = email !== null && loginId !== null;

  return (
    <main className="flex min-h-svh items-center justify-center bg-sidebar p-4">
      <Card className="w-full max-w-sm">
        <CardHeader>
          <CardTitle>
            <h1>{codeSent ? "Check your email" : "Log in to serch"}</h1>
          </CardTitle>
          <CardDescription>
            {codeSent
              ? `Enter the 6-digit code sent to ${email}.`
              : "Enter your email and we will send you a login code."}
          </CardDescription>
        </CardHeader>
        <CardContent>
          {codeSent ? (
            <CodeForm email={email} loginId={loginId} />
          ) : (
            <EmailForm />
          )}
        </CardContent>
      </Card>
    </main>
  );
}
