import { useQueryClient } from "@tanstack/react-query";
import { LogOut, Scale, UserRound } from "lucide-react";
import type { ReactNode } from "react";
import { Link, useNavigate } from "react-router";

import { api } from "../api/client";
import { useMe } from "../api/hooks";
import { Badge } from "./ui";

export function Logo({ light = false }: { light?: boolean }) {
  return (
    <span className="inline-flex items-center gap-2">
      <span className="grid size-8 place-items-center rounded-lg bg-ink-900 text-brass-400">
        <Scale className="size-5" aria-hidden />
      </span>
      <span className={`font-serif text-xl font-semibold tracking-tight ${light ? "text-white" : "text-ink-900"}`}>ALIA</span>
    </span>
  );
}

export function Layout({ children }: { children: ReactNode }) {
  const { data: user } = useMe();
  const qc = useQueryClient();
  const navigate = useNavigate();

  const logout = async () => {
    await api.logout().catch(() => undefined);
    qc.clear();
    navigate("/login");
  };

  return (
    <div className="flex min-h-screen flex-col">
      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/90 backdrop-blur">
        <div className="mx-auto flex h-14 max-w-7xl items-center justify-between px-4">
          <Link to="/" aria-label="ALIA home">
            <Logo />
          </Link>
          <nav className="flex items-center gap-1 sm:gap-3">
            <Link to="/" className="rounded-md px-2 py-1 text-sm font-medium text-slate-600 hover:text-ink-900">
              Cases
            </Link>
            <Link
              to="/account"
              className="flex items-center gap-1.5 rounded-md px-2 py-1 text-sm font-medium text-slate-600 hover:text-ink-900"
            >
              <UserRound className="size-4" aria-hidden />
              <span className="hidden sm:inline">{user?.full_name.split(" ")[0]}</span>
              {user?.plan === "pro" && <Badge tone="amber">Pro</Badge>}
            </Link>
            <button onClick={logout} className="rounded-md p-1.5 text-slate-500 hover:bg-slate-100" aria-label="Sign out" title="Sign out">
              <LogOut className="size-4" />
            </button>
          </nav>
        </div>
      </header>
      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6">{children}</main>
      <footer className="border-t border-slate-200 px-4 py-4 text-center text-xs text-slate-500">
        ALIA is an AI research assistant, not a substitute for professional legal judgment. Always verify against the
        record and official sources.
      </footer>
    </div>
  );
}
