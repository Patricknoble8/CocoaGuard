"use client";

import { Menu } from "lucide-react";
import { useState } from "react";

import { Logo } from "@/components/brand/logo";
import { NavLink } from "@/components/layout/nav-link";
import { UserProfileButton } from "@/components/layout/user-profile";
import { useAuth } from "@/hooks/use-auth";
import { Button } from "@/components/ui/button";
import { ButtonLink } from "@/components/ui/button-link";
import { Separator } from "@/components/ui/separator";
import {
  Sheet,
  SheetContent,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet";
import { APP_TAGLINE } from "@/lib/constants";
import { mainNavItems } from "@/lib/navigation";
export function AppNavbar() {
  const [mobileOpen, setMobileOpen] = useState(false);
  const { isAuthenticated } = useAuth();

  return (
    <header className="sticky top-0 z-40 border-b border-border/80 bg-card/90 backdrop-blur-md supports-backdrop-filter:bg-card/75">
      <div className="mx-auto flex h-14 max-w-7xl items-center gap-3 px-4 sm:h-16 sm:px-6 lg:px-8">
        <Logo size="md" priority />

        <nav
          className="ml-4 hidden flex-1 items-center justify-center gap-1 md:flex"
          aria-label="Main"
        >
          {mainNavItems.map((item) => (
            <NavLink key={item.href} item={item} className="px-2.5 py-1.5" />
          ))}
        </nav>

        <div className="ml-auto flex items-center gap-1 sm:gap-2">
          {!isAuthenticated ? (
            <ButtonLink href="/login" size="sm" className="sm:hidden">
              Sign in
            </ButtonLink>
          ) : null}
          <UserProfileButton />

          <Sheet open={mobileOpen} onOpenChange={setMobileOpen}>
            <SheetTrigger
              render={
                <Button
                  variant="outline"
                  size="icon"
                  className="md:hidden"
                  aria-label="Open menu"
                />
              }
            >
              <Menu className="size-4" />
            </SheetTrigger>
            <SheetContent side="left" className="w-[min(100%,20rem)] p-0">
              <SheetHeader className="border-b border-border px-4 py-4 text-left">
                <SheetTitle className="font-semibold">
                  <Logo size="sm" href="/" />
                </SheetTitle>
              </SheetHeader>
              <nav
                className="flex flex-col gap-1 p-3"
                aria-label="Mobile main"
              >
                {mainNavItems.map((item) => (
                  <NavLink
                    key={item.href}
                    item={item}
                    onClick={() => setMobileOpen(false)}
                  />
                ))}
              </nav>
              <Separator />
              {!isAuthenticated ? (
                <div className="flex flex-col gap-2 p-3">
                  <ButtonLink
                    href="/login"
                    className="w-full"
                    onClick={() => setMobileOpen(false)}
                  >
                    Sign in
                  </ButtonLink>
                  <ButtonLink
                    href="/register"
                    variant="outline"
                    className="w-full"
                    onClick={() => setMobileOpen(false)}
                  >
                    Create account
                  </ButtonLink>
                </div>
              ) : null}
              <p className="px-4 py-3 text-xs text-muted-foreground">
                {APP_TAGLINE}
              </p>
            </SheetContent>
          </Sheet>
        </div>
      </div>
    </header>
  );
}
