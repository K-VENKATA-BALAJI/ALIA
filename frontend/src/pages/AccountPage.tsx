import { useQueryClient } from "@tanstack/react-query";
import { Check, Crown, ShieldAlert } from "lucide-react";
import { type FormEvent, useState } from "react";
import { useNavigate } from "react-router";

import { api } from "../api/client";
import { keys, useMe, usePlans } from "../api/hooks";
import { Badge, Button, Card, ErrorNote, Field, Spinner } from "../components/ui";
import { relativeDate } from "../lib/format";
import { openCheckout } from "../lib/razorpay";

function Meter({ label, used, limit }: { label: string; used: number; limit: number }) {
  const pct = Math.min(100, Math.round((used / Math.max(limit, 1)) * 100));
  return (
    <div>
      <div className="mb-1 flex justify-between text-sm">
        <span className="text-slate-600">{label}</span>
        <span className="font-medium text-slate-900">
          {used} / {limit}
        </span>
      </div>
      <div className="h-2 rounded-full bg-slate-100" role="progressbar" aria-valuenow={used} aria-valuemax={limit} aria-label={label}>
        <div className={`h-2 rounded-full ${pct >= 90 ? "bg-red-500" : "bg-ink-700"}`} style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}

export function AccountPage() {
  const { data: user } = useMe();
  const { data: plans } = usePlans();
  const qc = useQueryClient();
  const navigate = useNavigate();
  const [payError, setPayError] = useState<unknown>(null);
  const [paying, setPaying] = useState(false);
  const [deleteError, setDeleteError] = useState<unknown>(null);
  const [deleting, setDeleting] = useState(false);

  if (!user || !plans) return <Spinner />;

  const upgrade = async () => {
    setPaying(true);
    setPayError(null);
    try {
      const order = await api.createOrder();
      const result = await openCheckout({
        key: order.key_id,
        order_id: order.order_id,
        amount: order.amount_paise,
        currency: order.currency,
        name: "ALIA",
        description: `Pro plan — ${plans.pro_period_days} days`,
        prefill: { name: user.full_name, email: user.email },
        theme: { color: "#13254a" },
      });
      if (result) qc.setQueryData(keys.me, await api.verifyPayment(result));
    } catch (err) {
      setPayError(err);
    } finally {
      setPaying(false);
    }
  };

  const deleteAccount = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const password = String(new FormData(e.currentTarget).get("password"));
    if (!window.confirm("Permanently delete your account, all cases and documents? This cannot be undone.")) return;
    setDeleting(true);
    setDeleteError(null);
    try {
      await api.deleteAccount(password);
      qc.clear();
      navigate("/login");
    } catch (err) {
      setDeleteError(err);
      setDeleting(false);
    }
  };

  const proFeatures = [
    `${plans.limits.pro.document} documents / month`,
    `${plans.limits.pro.ai_request} AI questions, explanations & briefs / month`,
  ];

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <h1 className="font-serif text-3xl font-semibold text-ink-900">Account</h1>

      <Card className="p-6">
        <div className="mb-5 flex flex-wrap items-center justify-between gap-2">
          <div>
            <p className="font-semibold text-slate-900">{user.full_name}</p>
            <p className="text-sm text-slate-500">{user.email}</p>
          </div>
          {user.plan === "pro" ? (
            <Badge tone="amber">Pro · renews/expires {user.plan_expires_at ? relativeDate(user.plan_expires_at) : ""}</Badge>
          ) : (
            <Badge>Free plan</Badge>
          )}
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <Meter label="Documents this month" used={user.usage.documents_used} limit={user.usage.documents_limit} />
          <Meter label="AI requests this month" used={user.usage.ai_requests_used} limit={user.usage.ai_requests_limit} />
        </div>
      </Card>

      <Card className="overflow-hidden">
        <div className="bg-ink-950 p-6 text-white">
          <h2 className="flex items-center gap-2 font-serif text-2xl font-semibold">
            <Crown className="size-5 text-brass-400" aria-hidden /> ALIA Pro
          </h2>
          <p className="mt-1 text-3xl font-semibold">
            ₹{plans.pro_price_inr}
            <span className="text-base font-normal text-slate-300"> / {plans.pro_period_days} days</span>
          </p>
        </div>
        <div className="p-6">
          <ul className="mb-5 space-y-2">
            {proFeatures.map((f) => (
              <li key={f} className="flex items-center gap-2 text-sm">
                <Check className="size-4 text-emerald-600" aria-hidden /> {f}
              </li>
            ))}
          </ul>
          {plans.billing_enabled ? (
            <Button onClick={upgrade} loading={paying}>
              {user.plan === "pro" ? `Extend by ${plans.pro_period_days} days` : "Upgrade with UPI / card"}
            </Button>
          ) : (
            <p className="text-sm text-slate-500">Online payments are coming soon.</p>
          )}
          <ErrorNote error={payError} className="mt-3" />
        </div>
      </Card>

      <Card className="border-red-200 p-6">
        <h2 className="mb-1 flex items-center gap-2 font-semibold text-red-700">
          <ShieldAlert className="size-4" aria-hidden /> Delete account
        </h2>
        <p className="mb-4 text-sm text-slate-600">
          Permanently erases your account, every case, extracted text, analysis and chat. Payment records are kept only as
          required for accounting.
        </p>
        <form onSubmit={deleteAccount} className="flex flex-wrap items-end gap-3">
          <Field label="Confirm with your password" name="password" type="password" autoComplete="current-password" required className="min-w-56 flex-1" />
          <Button type="submit" variant="danger" loading={deleting}>
            Delete everything
          </Button>
        </form>
        <ErrorNote error={deleteError} className="mt-3" />
      </Card>
    </div>
  );
}
