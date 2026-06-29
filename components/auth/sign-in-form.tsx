"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";

import { PasswordResetDialog } from "@/components/auth/password-reset-dialog";
import { Logo } from "@/components/brand/logo";
import { useAuth } from "@/hooks/use-auth";
import { MIN_PASSWORD_LENGTH } from "@/lib/auth-constants";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { ButtonLink } from "@/components/ui/button-link";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

export function SignInForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { signIn } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [resetOpen, setResetOpen] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const redirectTo = searchParams.get("redirect") ?? "/dashboard";

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setIsSubmitting(true);

    const result = await signIn({ email, password });
    setIsSubmitting(false);

    if (result.error) {
      setError(result.error);
      return;
    }

    router.push(redirectTo);
    router.refresh();
  }

  return (
    <>
      <Card className="mx-auto w-full max-w-md">
      <div className="flex justify-center border-b border-border px-6 pt-6 pb-2">
        <Logo size="md" href="/" />
      </div>
      <CardHeader>
        <CardTitle>Sign in</CardTitle>
        <CardDescription>
          Access your scans, history, and farm profile on CocoaGuard.
        </CardDescription>
      </CardHeader>
      <form onSubmit={handleSubmit}>
        <CardContent className="space-y-4">
          {error ? (
            <Alert variant="destructive">
              <AlertDescription>{error}</AlertDescription>
            </Alert>
          ) : null}

          <div className="space-y-2">
            <Label htmlFor="email">Email</Label>
            <Input
              id="email"
              type="email"
              autoComplete="email"
              required
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              placeholder="you@farm.com"
            />
          </div>

          <div className="space-y-2">
            <div className="flex items-center justify-between gap-3">
              <Label htmlFor="password">Password</Label>
              <Button
                type="button"
                variant="link"
                className="h-auto p-0 text-xs"
                onClick={() => setResetOpen(true)}
              >
                Forgot password?
              </Button>
            </div>
            <Input
              id="password"
              type="password"
              autoComplete="current-password"
              required
              minLength={MIN_PASSWORD_LENGTH}
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
          </div>
        </CardContent>
        <CardFooter className="flex flex-col gap-3">
          <Button
            type="submit"
            className="w-full"
            disabled={isSubmitting}
          >
            {isSubmitting ? "Signing in..." : "Sign in"}
          </Button>
          <p className="text-center text-sm text-muted-foreground">
            No account?{" "}
            <ButtonLink href="/register" variant="link" className="h-auto p-0">
              Create one
            </ButtonLink>
          </p>
        </CardFooter>
      </form>
      </Card>
      {resetOpen ? (
        <PasswordResetDialog
          open={resetOpen}
          onOpenChange={setResetOpen}
          defaultEmail={email}
        />
      ) : null}
    </>
  );
}
