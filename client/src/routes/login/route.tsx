import { createFileRoute, redirect } from "@tanstack/react-router";

import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { LoginCodeForm } from "@/features/auth/components/login-code-form";
import { RequestLoginCodeForm } from "@/features/auth/components/request-login-code-form";
import { usePendingLoginStore } from "@/features/auth/store/use-pending-login-store";
import { currentUserQueryOptions } from "@/integrations/api/auth/queries";

export const Route = createFileRoute("/login")({
  beforeLoad: async ({ context: { queryClient } }) => {
    const user = await queryClient.query({
      ...currentUserQueryOptions(),
      staleTime: "static",
    });

    if (user) {
      throw redirect({ to: "/" });
    }
  },
  component: LoginPage,
});

function LoginPage() {
  const { email, loginId } = usePendingLoginStore();

  const isLoginCodeSent = email !== null && loginId !== null;

  return (
    <main className="flex min-h-svh items-center justify-center bg-sidebar p-4">
      <Card className="w-full max-w-sm">
        <CardHeader>
          <CardTitle>
            <h1>{isLoginCodeSent ? "Check your email" : "Log in to serch"}</h1>
          </CardTitle>
          <CardDescription>
            {isLoginCodeSent
              ? `Enter the 6-digit code sent to ${email}.`
              : "Enter your email and we will send you a login code."}
          </CardDescription>
        </CardHeader>
        <CardContent>
          {isLoginCodeSent ? (
            <LoginCodeForm email={email} loginId={loginId} />
          ) : (
            <RequestLoginCodeForm />
          )}
        </CardContent>
      </Card>
    </main>
  );
}
