"use client";

import { Suspense } from "react";

import { SignInForm } from "@/components/auth/sign-in-form";

export function SignInPageContent() {
  return (
    <Suspense
      fallback={
        <div className="py-12 text-center text-sm text-muted-foreground">
          Loading…
        </div>
      }
    >
      <SignInForm />
    </Suspense>
  );
}
