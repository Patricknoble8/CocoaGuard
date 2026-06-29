import type { ReactNode } from "react";

import { AppNavbar } from "@/components/layout/app-navbar";

type AppShellProps = {
  children: ReactNode;
};

export function AppShell({ children }: AppShellProps) {
  return (
    <div className="flex min-h-dvh flex-col">
      <AppNavbar />
      {children}
    </div>
  );
}
