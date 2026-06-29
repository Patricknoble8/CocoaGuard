import type { ReactNode } from "react";

import { AppSidebar, MobileSidebarTrigger } from "@/components/layout/app-sidebar";

type DashboardShellProps = {
  children: ReactNode;
};

export function DashboardShell({ children }: DashboardShellProps) {
  return (
    <div className="flex min-h-[calc(100dvh-3.5rem)] flex-1 sm:min-h-[calc(100dvh-4rem)]">
      <AppSidebar />
      <div className="flex min-w-0 flex-1 flex-col">
        <MobileSidebarTrigger />
        <main className="flex-1 bg-muted/30">
          <div className="mx-auto w-full max-w-6xl p-4 sm:p-6 lg:p-8">
            {children}
          </div>
        </main>
      </div>
    </div>
  );
}
