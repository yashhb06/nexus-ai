"use client";

import { useRouter } from "next/navigation";
import { type FormEvent, useState } from "react";
import { Button, ErrorState } from "@/components/common/ui";
import { api } from "@/lib/api";

export const FIELD =
  "border-line bg-surface mt-1.5 block min-h-11 w-full rounded-lg border px-3 text-base sm:text-sm";

export function LoginForm({ expired }: { expired: boolean }) {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setError(null);
    try {
      await api("/auth/login", "POST", {
        employee_id: form.get("employee_id"),
        password: form.get("password"),
      });
      router.replace("/overview");
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  }

  return (
    <form method="post" onSubmit={submit} className="space-y-4">
      {error && <ErrorState message={error} />}
      {expired && !error && (
        <p role="status" className="bg-warn-soft text-warn rounded-lg p-3 text-sm">
          Your session has ended. Please sign in again.
        </p>
      )}
      <label className="block text-sm font-medium">
        Employee ID
        <input
          name="employee_id"
          required
          autoComplete="username"
          autoCapitalize="characters"
          pattern="[Ee][0-9]{3,6}"
          title="E followed by digits, such as E102"
          placeholder="E102"
          className={FIELD}
        />
      </label>
      <label className="block text-sm font-medium">
        Password
        <input
          name="password"
          type="password"
          required
          autoComplete="current-password"
          className={FIELD}
        />
      </label>
      <Button type="submit" disabled={busy} className="w-full">
        {busy ? "Signing in…" : "Sign in"}
      </Button>
      <div className="border-line text-muted rounded-lg border border-dashed p-4 text-sm leading-relaxed">
        <p className="text-ink font-medium">Demo access</p>
        <p>
          Sign in as <strong className="text-ink">E102</strong>, a software engineer. The password is
          the <code>DEMO_PASSWORD</code> value in your <code>.env</code> file.
        </p>
      </div>
    </form>
  );
}
