import { useQueryClient } from "@tanstack/react-query";
import { CalendarClock, FileSearch, Languages, MessageSquareQuote, ShieldCheck, Shuffle } from "lucide-react";
import { type FormEvent, type ReactNode, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router";

import { api } from "../api/client";
import { keys, usePlans } from "../api/hooks";
import { Logo } from "../components/Layout";
import { Button, ErrorNote, Field } from "../components/ui";

const FEATURES = [
  { icon: CalendarClock, title: "List of Dates & Synopsis", text: "Court-ready, drafted from your whole case bundle." },
  { icon: FileSearch, title: "Judgment breakdown", text: "Facts, issues, arguments, ratio, obiter, statutes, citations." },
  { icon: MessageSquareQuote, title: "Answers with page references", text: "Every answer links to the exact page." },
  { icon: Shuffle, title: "IPC → BNS mapping", text: "Old sections mapped to BNS, BNSS and BSA automatically." },
  { icon: Languages, title: "Indian languages", text: "OCR and translation for Hindi, Telugu, Tamil and more." },
  { icon: ShieldCheck, title: "Confidential by design", text: "Original PDFs are never stored. Delete anytime." },
];

function AuthShell({ title, subtitle, children }: { title: string; subtitle: string; children: ReactNode }) {
  return (
    <div className="grid min-h-screen lg:grid-cols-2">
      <aside className="hidden flex-col justify-between bg-ink-950 p-10 text-white lg:flex">
        <Logo light />
        <div>
          <h2 className="font-serif text-4xl leading-tight font-semibold">
            Your case file,
            <br />
            <span className="text-brass-400">read and organised in minutes.</span>
          </h2>
          <ul className="mt-10 grid gap-5 xl:grid-cols-2">
            {FEATURES.map(({ icon: Icon, title, text }) => (
              <li key={title} className="flex gap-3">
                <Icon className="mt-0.5 size-5 shrink-0 text-brass-400" aria-hidden />
                <div>
                  <p className="font-medium">{title}</p>
                  <p className="text-sm text-slate-300">{text}</p>
                </div>
              </li>
            ))}
          </ul>
        </div>
        <p className="text-xs text-slate-400">Built for advocates practising in Indian courts.</p>
      </aside>
      <section className="flex items-center justify-center p-6">
        <div className="w-full max-w-sm">
          <div className="mb-8 lg:hidden">
            <Logo />
          </div>
          <h1 className="font-serif text-3xl font-semibold text-ink-900">{title}</h1>
          <p className="mt-1 mb-6 text-sm text-slate-500">{subtitle}</p>
          {children}
        </div>
      </section>
    </div>
  );
}

function useAuthSubmit(action: (form: FormData) => Promise<unknown>) {
  const [error, setError] = useState<unknown>(null);
  const [pending, setPending] = useState(false);
  const qc = useQueryClient();
  const navigate = useNavigate();
  const location = useLocation();
  const from = (location.state as { from?: string } | null)?.from ?? "/";

  const onSubmit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setPending(true);
    setError(null);
    try {
      const user = await action(new FormData(e.currentTarget));
      qc.setQueryData(keys.me, user);
      navigate(from, { replace: true });
    } catch (err) {
      setError(err);
    } finally {
      setPending(false);
    }
  };
  return { error, pending, onSubmit };
}

export function LoginPage() {
  const { error, pending, onSubmit } = useAuthSubmit((f) =>
    api.login({ email: String(f.get("email")), password: String(f.get("password")) }),
  );
  return (
    <AuthShell title="Welcome back" subtitle="Sign in to your case files.">
      <form onSubmit={onSubmit} className="space-y-4">
        <Field label="Email" name="email" type="email" autoComplete="email" required />
        <Field label="Password" name="password" type="password" autoComplete="current-password" required />
        <ErrorNote error={error} />
        <Button type="submit" loading={pending} className="w-full">
          Sign in
        </Button>
      </form>
      <p className="mt-6 text-center text-sm text-slate-500">
        New to ALIA?{" "}
        <Link to="/register" className="font-medium text-ink-700 hover:underline">
          Create a free account
        </Link>
      </p>
    </AuthShell>
  );
}

export function RegisterPage() {
  const { data: plans } = usePlans();
  const { error, pending, onSubmit } = useAuthSubmit((f) =>
    api.register({
      full_name: String(f.get("full_name")),
      email: String(f.get("email")),
      password: String(f.get("password")),
    }),
  );
  return (
    <AuthShell title="Create your account" subtitle={`Free plan includes ${plans?.limits.free.document ?? 5} documents a month. No card needed.`}>
      <form onSubmit={onSubmit} className="space-y-4">
        <Field label="Full name" name="full_name" autoComplete="name" required maxLength={120} />
        <Field label="Email" name="email" type="email" autoComplete="email" required />
        <Field
          label="Password"
          name="password"
          type="password"
          autoComplete="new-password"
          required
          minLength={8}
          hint="At least 8 characters."
        />
        <ErrorNote error={error} />
        <Button type="submit" loading={pending} className="w-full">
          Create account
        </Button>
        <p className="text-xs text-slate-500">
          By continuing you agree that ALIA is an assistant and its output must be verified before use in any filing.
        </p>
      </form>
      <p className="mt-6 text-center text-sm text-slate-500">
        Already have an account?{" "}
        <Link to="/login" className="font-medium text-ink-700 hover:underline">
          Sign in
        </Link>
      </p>
    </AuthShell>
  );
}
