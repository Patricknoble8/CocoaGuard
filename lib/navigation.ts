import type { LucideIcon } from "lucide-react";
import {
  BookOpen,
  Clock,
  Home,
  LayoutDashboard,
  Leaf,
  Upload,
  UserCircle,
} from "lucide-react";

export type NavItem = {
  title: string;
  href: string;
  icon: LucideIcon;
};

export const mainNavItems: NavItem[] = [
  { title: "Home", href: "/", icon: Home },
  { title: "Upload", href: "/upload", icon: Upload },
  { title: "History", href: "/history", icon: Clock },
  { title: "Diseases", href: "/diseases", icon: BookOpen },
  { title: "Dashboard", href: "/dashboard", icon: LayoutDashboard },
];

export const sidebarNavItems: NavItem[] = [
  { title: "Dashboard", href: "/dashboard", icon: LayoutDashboard },
  { title: "Upload Image", href: "/upload", icon: Upload },
  { title: "Prediction History", href: "/history", icon: Clock },
  { title: "Disease Library", href: "/diseases", icon: Leaf },
  { title: "Account", href: "/account", icon: UserCircle },
];

export function isDashboardRoute(pathname: string): boolean {
  return sidebarNavItems.some(
    (item) =>
      pathname === item.href || pathname.startsWith(`${item.href}/`),
  );
}
