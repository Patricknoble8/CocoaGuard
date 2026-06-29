"use client";

import { useAuth } from "@/hooks/use-auth";
import { getUserInitials } from "@/lib/user-utils";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { ButtonLink } from "@/components/ui/button-link";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

export { UserProfileButton } from "@/components/layout/user-menu";

export function UserProfileCard() {
  const { authError, user, isLoading } = useAuth();

  if (isLoading) {
    return (
      <Card size="sm" className="border-dashed">
        <CardHeader>
          <CardTitle className="text-sm">Loading...</CardTitle>
        </CardHeader>
      </Card>
    );
  }

  if (authError) {
    return (
      <Card size="sm" className="border-destructive/40">
        <CardHeader>
          <CardTitle className="text-sm">Account unavailable</CardTitle>
          <CardDescription>{authError}</CardDescription>
        </CardHeader>
        <CardContent>
          <ButtonLink href="/login" className="w-full">
            Sign in
          </ButtonLink>
        </CardContent>
      </Card>
    );
  }

  if (!user) {
    return (
      <Card size="sm">
        <CardHeader>
          <CardTitle className="text-sm">Guest</CardTitle>
          <CardDescription>
            Sign in to save your profile and manage your account.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-2">
          <ButtonLink href="/login" className="w-full">
            Sign in
          </ButtonLink>
          <ButtonLink href="/register" variant="outline" className="w-full">
            Create account
          </ButtonLink>
        </CardContent>
      </Card>
    );
  }

  const initials = getUserInitials(user.name);

  return (
    <Card size="sm">
      <CardHeader className="flex-row items-center gap-3 space-y-0">
        <Avatar>
          <AvatarFallback className="bg-primary/15 text-primary font-semibold">
            {initials}
          </AvatarFallback>
        </Avatar>
        <div className="min-w-0 flex-1">
          <CardTitle className="truncate text-sm">{user.name}</CardTitle>
          <CardDescription className="truncate">{user.email}</CardDescription>
        </div>
      </CardHeader>
      <CardContent className="flex flex-col gap-2">
        {user.farm.name ? (
          <p className="text-xs text-muted-foreground">
            <span className="font-medium text-foreground">Farm:</span>{" "}
            {user.farm.name}
          </p>
        ) : null}
        <ButtonLink
          href="/account"
          variant="outline"
          size="sm"
          className="w-full"
        >
          Profile & account
        </ButtonLink>
      </CardContent>
    </Card>
  );
}
