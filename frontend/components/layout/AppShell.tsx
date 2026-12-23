"use client";

import {
  BookOpen,
  CalendarDays,
  Laptop,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquareText,
  Settings,
  Ticket,
  X,
} from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { createContext, type ReactNode, useContext, useState } from "react";
import { LogoMark } from "@/components/common/Logo";
import { ErrorState } from "@/components/common/ui";
import { useApi } from "@/hooks/useApi";
import { api } from "@/lib/api";
import type { CurrentUser } from "@/types/api";

const NAVIGATION = [
  { href: "/overview", label: "Overview", icon: LayoutDashboard },
  { href: "/assistant", label: "AI Assistant", icon: MessageSquareText },
  { href: "/leave", label: "My Leave", icon: CalendarDays },
  { href: "/assets", label: "My Assets", icon: Laptop },
  { href: "/tickets", label: "Support Tickets", icon: Ticket },
  { href: "/knowledge", label: "Knowledge Base", icon: BookOpen },
  { href: "/settings", label: "Settings", icon: Settings },
];

const UserContext = createContext<CurrentUser | null>(null);

export function useUser(): CurrentUser {
  const user = useContext(UserContext);
  if (!user) throw new Error("useUser must be used inside AppShell");
  return user;
}

async function signOut() {
  await api("/auth/logout", "POST").catch(() => undefined);
  // A full page load drops everything held in memory for this employee.
  // eslint-disable-next-line @next/next/no-location-assign-relative-destination
  location.assign("/login");
}

export function AppShell({ children }: { children: ReactNode }) {
  const user = useApi<CurrentUser>("/auth/me");
  const path = usePathname();
  const [open, setOpen] = useState(false);

  if (user.error) {
    return (
      <main className="mx-auto max-w-md p-8">
        <ErrorState message={user.error} onRetry={user.reload} />
      </main>
    );
  }
  if (!user.data) {
    return (
      <div role="status" className="grid min-h-dvh place-items-center">
        <span className="sr-only">Loading</span>
        <LogoMark className="size-12 animate-pulse" />
      </div>
    );
  }

  return (
    <UserContext value={user.data}>
      <a
        href="#main"
        className="bg-surface sr-only z-50 rounded-lg p-3 focus:not-sr-only focus:fixed focus:top-3 focus:left-3"
      >
        Skip to content
      </a>
      <div className="flex h-dvh flex-col lg:flex-row">
        <div className="bg-navy-950 flex items-center gap-3 px-4 py-3 text-white lg:hidden">
          <button
            type="button"
            onClick={() => setOpen(true)}
            aria-label="Open menu"
            className="grid size-10 place-items-center"
          >
            <Menu className="size-5" />
          </button>
          <span className="font-semibold">NEXUS AI</span>
        </div>
        {open && (
          <button
            type="button"
            aria-label="Close menu"
            onClick={() => setOpen(false)}
            className="bg-navy-950/50 fixed inset-0 z-30 lg:hidden"
          />
        )}
        <aside
          className={`bg-navy-950 text-navy-100 fixed inset-y-0 left-0 z-40 flex w-64 shrink-0 flex-col p-4 transition-[translate,visibility] lg:visible lg:static lg:translate-x-0 ${open ? "" : "invisible -translate-x-full"}`}
        >
          <div className="mb-8 flex items-center gap-3 px-2 pt-1">
            <LogoMark />
            <div className="flex-1 leading-tight">
              <p className="font-semibold text-white">NEXUS AI</p>
              <p className="text-navy-300 text-xs">HR and IT helpdesk</p>
            </div>
            <button
              type="button"
              onClick={() => setOpen(false)}
              aria-label="Close menu"
              className="lg:hidden"
            >
              <X className="size-5" />
            </button>
          </div>
          <nav aria-label="Main" className="flex-1 space-y-1 overflow-y-auto">
            {NAVIGATION.map(({ href, label, icon: Icon }) => {
              const active = path.startsWith(href);
              return (
                <Link
                  key={href}
                  href={href}
                  onClick={() => setOpen(false)}
                  aria-current={active ? "page" : undefined}
                  className={`flex min-h-10 items-center gap-3 rounded-lg px-3 text-sm transition-colors ${
                    active
                      ? "bg-navy-800 font-medium text-white"
                      : "text-navy-300 hover:bg-navy-900 hover:text-white"
                  }`}
                >
                  <Icon className="size-[18px]" aria-hidden />
                  {label}
                </Link>
              );
            })}
          </nav>
          <div className="border-navy-800 flex items-center gap-3 border-t pt-4">
            <div className="min-w-0 flex-1 px-2">
              <p className="truncate text-sm font-medium text-white">{user.data.full_name}</p>
              <p className="text-navy-300 text-xs">{user.data.employee_id}</p>
            </div>
            <button
              type="button"
              onClick={signOut}
              aria-label="Sign out"
              title="Sign out"
              className="text-navy-300 hover:bg-navy-800 grid size-10 place-items-center rounded-lg hover:text-white"
            >
              <LogOut className="size-[18px]" />
            </button>
          </div>
        </aside>
        <main id="main" className="min-h-0 min-w-0 flex-1 overflow-y-auto">
          {children}
        </main>
      </div>
    </UserContext>
  );
}
