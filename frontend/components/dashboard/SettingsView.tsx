"use client";

import { ShieldCheck } from "lucide-react";
import { type ReactNode, useState } from "react";
import { Async, Button, Card, CardTitle, PageHeader } from "@/components/common/ui";
import { FIELD } from "@/components/layout/LoginForm";
import { useApi } from "@/hooks/useApi";
import { setPreferences, usePreferences } from "@/hooks/usePreferences";
import { useSpeechSynthesis } from "@/hooks/useSpeechSynthesis";
import { formatDate } from "@/lib/format";
import type { Employee } from "@/types/api";

const LANGUAGES = [
  ["en-IN", "English (India)"],
  ["en-GB", "English (UK)"],
  ["en-US", "English (US)"],
];

export function SettingsView() {
  const profile = useApi<Employee>("/employee/me");
  const preferences = usePreferences();
  const speech = useSpeechSynthesis(preferences.speechLanguage, preferences.speechRate);
  const [notice, setNotice] = useState<string | null>(null);

  async function toggleNotifications(on: boolean) {
    setNotice(null);
    if (on) {
      if (!("Notification" in window)) {
        setNotice("This browser doesn't support notifications.");
        return;
      }
      if ((await Notification.requestPermission()) !== "granted") {
        setNotice("Notifications are blocked. Allow them in your browser's site settings.");
        return;
      }
    }
    setPreferences({ notifyWhenHidden: on });
  }

  return (
    <div className="mx-auto max-w-3xl space-y-5 p-5 lg:p-8">
      <PageHeader title="Settings" description="Your profile and preferences for this browser." />
      <Card>
        <CardTitle>Profile</CardTitle>
        <Async state={profile}>
          {(p) => (
            <dl className="grid gap-4 text-sm sm:grid-cols-2">
              {[
                ["Name", p.full_name],
                ["Employee ID", p.employee_id],
                ["Role", p.job_title],
                ["Department", p.department],
                ["Work email", p.email],
                ["Location", p.location],
                ["Manager", p.manager.full_name ?? "None"],
                ["Joined", formatDate(p.hire_date)],
              ].map(([term, value]) => (
                <div key={term}>
                  <dt className="text-muted">{term}</dt>
                  <dd className="font-medium break-words">{value}</dd>
                </div>
              ))}
            </dl>
          )}
        </Async>
        <p className="text-muted mt-4 text-sm">To correct these details, contact HR.</p>
      </Card>
      <Card>
        <CardTitle>Voice</CardTitle>
        <div className="space-y-5">
          <Toggle
            checked={preferences.speakAnswers}
            onChange={(speakAnswers) => setPreferences({ speakAnswers })}
            title="Read every answer aloud"
          >
            In voice mode, answers are always read aloud.
          </Toggle>
          <label className="block text-sm font-medium">
            Language and accent
            <select
              className={FIELD}
              value={preferences.speechLanguage}
              onChange={(e) => setPreferences({ speechLanguage: e.target.value })}
            >
              {LANGUAGES.map(([code, name]) => (
                <option key={code} value={code}>
                  {name}
                </option>
              ))}
            </select>
          </label>
          <label className="block text-sm font-medium">
            Speaking speed: {preferences.speechRate.toFixed(1)}×
            <input
              type="range"
              min={0.6}
              max={1.6}
              step={0.1}
              value={preferences.speechRate}
              onChange={(e) => setPreferences({ speechRate: Number(e.target.value) })}
              className="accent-accent mt-2 block w-full"
            />
          </label>
          <Button
            variant="secondary"
            disabled={!speech.supported}
            onClick={() => speech.speak("test", "Hello, this is how I will read your answers.")}
          >
            {speech.supported ? "Test voice" : "Speech isn't supported in this browser"}
          </Button>
        </div>
      </Card>
      <Card>
        <CardTitle>Notifications</CardTitle>
        <Toggle
          checked={preferences.notifyWhenHidden}
          onChange={toggleNotifications}
          title="Notify me when an answer is ready"
        >
          Only while this tab is open in the background. The notification doesn&apos;t show the
          answer.
        </Toggle>
        {notice && (
          <p role="alert" className="text-bad mt-3 text-sm">
            {notice}
          </p>
        )}
      </Card>
      <Card>
        <CardTitle>Security</CardTitle>
        <ul className="space-y-3 text-sm">
          {[
            "You can only see your own records. The data service checks your identity on every request.",
            "Phone numbers, emails, card numbers and ID numbers are removed from messages before they are processed or stored.",
            "Speech is turned into text by your browser, which may use its maker's speech service. NEXUS AI receives only the text.",
            "Your session ends automatically after a short time. Tickets are created only after you confirm.",
          ].map((text) => (
            <li key={text} className="flex gap-3">
              <ShieldCheck className="text-good mt-0.5 size-4 shrink-0" aria-hidden />
              {text}
            </li>
          ))}
        </ul>
      </Card>
    </div>
  );
}

function Toggle({
  checked,
  onChange,
  title,
  children,
}: {
  checked: boolean;
  onChange: (value: boolean) => void;
  title: string;
  children: ReactNode;
}) {
  return (
    <label className="flex cursor-pointer items-start justify-between gap-6 text-sm">
      <span>
        <span className="font-medium">{title}</span>
        <span className="text-muted block">{children}</span>
      </span>
      <input
        type="checkbox"
        role="switch"
        checked={checked}
        onChange={(e) => onChange(e.target.checked)}
        className="bg-navy-300 checked:bg-accent before:bg-surface relative h-6 w-11 shrink-0 cursor-pointer appearance-none rounded-full transition-colors before:absolute before:top-0.5 before:left-0.5 before:size-5 before:rounded-full before:transition-transform checked:before:translate-x-5"
      />
    </label>
  );
}
