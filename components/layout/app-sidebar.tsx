"use client";

import { PanelLeft } from "lucide-react";
import { useState } from "react";

import { Logo } from "@/components/brand/logo";
import { NavLink } from "@/components/layout/nav-link";
import { UserProfileCard } from "@/components/layout/user-profile";
import { Button } from "@/components/ui/button";
import { Separator } from "@/components/ui/separator";
import {
  Sheet,
  SheetContent,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet";
import { sidebarNavItems } from "@/lib/navigation";
import { cn } from "@/lib/utils";

function SidebarNav({ onNavigate }: { onNavigate?: () => void }) {
  return (
    <nav className="flex flex-col gap-1" aria-label="Dashboard">
      {sidebarNavItems.map((item) => (
        <NavLink key={item.href} item={item} onClick={onNavigate} />
      ))}
    </nav>
  );
}

export function AppSidebar({ className }: { className?: string }) {
  return (
    <aside
      className={cn(
        "hidden w-64 shrink-0 flex-col border-r border-border bg-sidebar lg:flex",
        className,
      )}
    >
      <div className="flex flex-1 flex-col gap-4 p-4">
        <Logo size="sm" className="mx-auto px-1 lg:mx-0" />
        <div>
          <p className="px-3 text-xs font-medium uppercase tracking-wider text-muted-foreground">
            Workspace
          </p>
          <div className="mt-2">
            <SidebarNav />
          </div>
        </div>
        <Separator className="mt-auto" />
        <UserProfileCard />
      </div>
    </aside>
  );
}

export function MobileSidebarTrigger() {
  const [open, setOpen] = useState(false);

  return (
    <div className="border-b border-border bg-card/50 px-4 py-3 lg:hidden">
      <Sheet open={open} onOpenChange={setOpen}>
        <SheetTrigger
          render={
            <Button variant="outline" size="sm" className="gap-2">
              <PanelLeft className="size-4" aria-hidden />
              Menu
            </Button>
          }
        />
        <SheetContent side="left" className="w-[min(100%,18rem)] p-0">
          <SheetHeader className="border-b border-border px-4 py-4 text-left">
            <SheetTitle className="text-base">
              <Logo size="sm" href="/" />
            </SheetTitle>
          </SheetHeader>
          <div className="flex flex-col gap-4 p-4">
            <SidebarNav onNavigate={() => setOpen(false)} />
            <UserProfileCard />
          </div>
        </SheetContent>
      </Sheet>
    </div>
  );
}
