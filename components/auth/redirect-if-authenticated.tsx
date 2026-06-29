"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

import { useAuth } from "@/hooks/use-auth";

type RedirectIfAuthenticatedProps = {
  children: React.ReactNode;
  to?: string;
};

export function RedirectIfAuthenticated({
  children,
  to = "/account",
}: RedirectIfAuthenticatedProps) {
  const router = useRouter();
  const { isAuthenticated, isLoading } = useAuth();

  useEffect(() => {
    if (!isLoading && isAuthenticated) {
      router.replace(to);
    }
  }, [isAuthenticated, isLoading, router, to]);

  if (isLoading || isAuthenticated) {
    return (
      <div className="flex min-h-[40vh] items-center justify-center text-sm text-muted-foreground">
        Loading…
      </div>
    );
  }

  return <>{children}</>;
}
