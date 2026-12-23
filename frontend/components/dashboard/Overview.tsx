"use client";

import { CalendarDays, Ticket as TicketIcon } from "lucide-react";
import Link from "next/link";
import { Async, Card, CardTitle, EmptyState, TicketStatusBadge } from "@/components/common/ui";
import { useUser } from "@/components/layout/AppShell";
import { useApi } from "@/hooks/useApi";
import { days, formatDate, label } from "@/lib/format";
import type { AssetList, Employee, LeaveOverview, TicketList } from "@/types/api";
import { LeaveMeters } from "./LeaveMeters";
import { QuickAsk } from "./QuickAsk";

const more = "text-accent-strong text-sm font-medium hover:underline";

function greeting() {
  const hour = new Date().getHours();
  return hour < 12 ? "Good morning" : hour < 17 ? "Good afternoon" : "Good evening";
}

export function Overview() {
  const user = useUser();
  const profile = useApi<Employee>("/employee/me");
  const leave = useApi<LeaveOverview>("/employee/leave");
  const assets = useApi<AssetList>("/employee/assets");
  const tickets = useApi<TicketList>("/tickets");

  return (
    <div className="mx-auto max-w-6xl space-y-5 p-5 lg:p-8">
      <h1 className="text-2xl font-semibold tracking-tight">
        {greeting()}, {user.full_name.split(" ")[0]}
      </h1>
      <QuickAsk />
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        <Card>
          <CardTitle
            action={
              <Link href="/leave" className={more}>
                View leave
              </Link>
            }
          >
            Leave remaining
          </CardTitle>
          <Async state={leave}>
            {({ balance }) => (
              <>
                <p className="mb-5 text-4xl font-semibold tracking-tight">
                  {balance.total_leave_remaining}
                  <span className="text-muted ml-2 text-sm font-normal tracking-normal">
                    days in {balance.year}
                  </span>
                </p>
                <LeaveMeters breakdown={balance.breakdown} />
              </>
            )}
          </Async>
        </Card>
        <Card>
          <CardTitle
            action={
              <Link href="/tickets" className={more}>
                View tickets
              </Link>
            }
          >
            Open tickets
          </CardTitle>
          <Async state={tickets}>
            {({ tickets }) => {
              const open = tickets.filter((t) => t.status === "OPEN" || t.status === "IN_PROGRESS");
              return (
                <>
                  <p className="mb-5 text-4xl font-semibold tracking-tight">{open.length}</p>
                  <ul className="space-y-3">
                    {open.slice(0, 3).map((t) => (
                      <li key={t.ticket_id} className="flex items-start justify-between gap-3 text-sm">
                        <span className="min-w-0">
                          <span className="block truncate font-medium">{t.subject}</span>
                          <span className="text-muted">{t.ticket_id}</span>
                        </span>
                        <TicketStatusBadge status={t.status} />
                      </li>
                    ))}
                  </ul>
                  {open.length === 0 && (
                    <p className="text-muted text-sm">You have nothing waiting on support.</p>
                  )}
                </>
              );
            }}
          </Async>
        </Card>
        <Card>
          <CardTitle
            action={
              <Link href="/assets" className={more}>
                View assets
              </Link>
            }
          >
            Assigned devices
          </CardTitle>
          <Async state={assets}>
            {({ count, assets }) => (
              <>
                <p className="mb-5 text-4xl font-semibold tracking-tight">{count}</p>
                <ul className="space-y-3">
                  {assets.slice(0, 3).map((a) => (
                    <li key={a.asset_tag} className="text-sm">
                      <span className="block font-medium">{a.model}</span>
                      <span className="text-muted">
                        {a.asset_type}, {a.asset_tag}
                      </span>
                    </li>
                  ))}
                </ul>
              </>
            )}
          </Async>
        </Card>
      </div>
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        <Card>
          <CardTitle>Your profile</CardTitle>
          <Async state={profile}>
            {(p) => (
              <dl className="space-y-3 text-sm">
                {[
                  ["Role", p.job_title],
                  ["Department", p.department],
                  ["Manager", p.manager.full_name ?? "None"],
                  ["Location", p.location],
                  ["Joined", formatDate(p.hire_date)],
                ].map(([term, value]) => (
                  <div key={term} className="flex justify-between gap-4">
                    <dt className="text-muted">{term}</dt>
                    <dd className="text-right font-medium">{value}</dd>
                  </div>
                ))}
              </dl>
            )}
          </Async>
        </Card>
        <Card className="lg:col-span-2">
          <CardTitle>Recent activity</CardTitle>
          <Activity leave={leave} tickets={tickets} />
        </Card>
      </div>
    </div>
  );
}

function Activity({
  leave,
  tickets,
}: {
  leave: ReturnType<typeof useApi<LeaveOverview>>;
  tickets: ReturnType<typeof useApi<TicketList>>;
}) {
  return (
    <Async state={leave}>
      {({ history }) => (
        <Async state={tickets}>
          {({ tickets }) => {
            const events = [
              ...tickets.map((t) => ({
                key: t.ticket_id,
                date: t.created_at,
                icon: TicketIcon,
                text: `${t.ticket_id} created: ${t.subject}`,
              })),
              ...history.map((r) => ({
                key: `${r.leave_type}-${r.start_date}`,
                date: r.start_date,
                icon: CalendarDays,
                text: `${label(r.leave_type)} leave, ${days(r.days)} (${r.status.toLowerCase()})`,
              })),
            ]
              .sort((a, b) => b.date.localeCompare(a.date))
              .slice(0, 5);
            if (!events.length) return <EmptyState title="Nothing yet" />;
            return (
              <ul className="space-y-4">
                {events.map(({ key, date, icon: Icon, text }) => (
                  <li key={key} className="flex items-center gap-3 text-sm">
                    <Icon className="text-muted size-4 shrink-0" aria-hidden />
                    <span className="min-w-0 flex-1 truncate">{text}</span>
                    <time dateTime={date} className="text-muted whitespace-nowrap">
                      {formatDate(date)}
                    </time>
                  </li>
                ))}
              </ul>
            );
          }}
        </Async>
      )}
    </Async>
  );
}
