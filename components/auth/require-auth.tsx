"use client";

import { useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { ButtonLink } from "@/components/ui/button-link";
import { useAuth } from "@/hooks/use-auth";

type RequireAuthProps = {
  children: ReactNode;
  redirectTo?: string;
};

export function RequireAuth({
  children,
  redirectTo = "/login",
}: RequireAuthProps) {
  const router = useRouter();
  const { authError, isAuthenticated, isLoading } = useAuth();

  useEffect(() => {
    if (!isLoading && !isAuthenticated && !authError) {
      router.replace(`${redirectTo}?redirect=/account`);
    }
  }, [authError, isAuthenticated, isLoading, redirectTo, router]);

  if (isLoading) {
    return (
      <div className="flex min-h-[40vh] items-center justify-center text-sm text-muted-foreground">
        Loading account...
      </div>
    );
  }

  if (authError && !isAuthenticated) {
    return (
      <div className="mx-auto flex min-h-[40vh] max-w-lg flex-col justify-center gap-4">
        <Alert variant="destructive">
          <AlertTitle>Local account service unavailable</AlertTitle>
          <AlertDescription>{authError}</AlertDescription>
        </Alert>
        <ButtonLink href={`${redirectTo}?redirect=/account`} className="w-fit">
          Go to sign in
        </ButtonLink>
      </div>
    );
  }

  if (!isAuthenticated) {
    return null;
  }

  return <>{children}</>;
}
