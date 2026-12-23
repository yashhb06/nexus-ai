"use client";

import { Async, Badge, Card, CardTitle, EmptyState, PageHeader, Table } from "@/components/common/ui";
import { useApi } from "@/hooks/useApi";
import { days, formatDate, label } from "@/lib/format";
import type { LeaveOverview } from "@/types/api";
import { LeaveMeters } from "./LeaveMeters";

export function LeaveView() {
  const leave = useApi<LeaveOverview>("/employee/leave");
  return (
    <div className="mx-auto max-w-6xl p-5 lg:p-8">
      <PageHeader title="My Leave" description="Your balance, leave taken and company holidays." />
      <Async state={leave} rows={6}>
        {({ balance, history, holidays }) => (
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
            <div className="space-y-5">
              <Card>
                <CardTitle>Remaining in {balance.year}</CardTitle>
                <p className="mb-5 text-4xl font-semibold tracking-tight">
                  {balance.total_leave_remaining}
                  <span className="text-muted ml-2 text-sm font-normal tracking-normal">days</span>
                </p>
                <LeaveMeters breakdown={balance.breakdown} />
              </Card>
              <Card>
                <CardTitle>Company holidays</CardTitle>
                <ul className="space-y-3 text-sm">
                  {holidays.map((h) => (
                    <li key={h.date} className="flex items-center justify-between gap-3">
                      <span>
                        <span className="font-medium">{h.name}</span>{" "}
                        {h.optional && <Badge>Optional</Badge>}
                      </span>
                      <time dateTime={h.date} className="text-muted whitespace-nowrap">
                        {h.weekday.slice(0, 3)}, {formatDate(h.date)}
                      </time>
                    </li>
                  ))}
                </ul>
              </Card>
            </div>
            <Card className="self-start lg:col-span-2">
              <CardTitle>Leave history</CardTitle>
              {history.length ? (
                <Table columns={["Type", "From", "To", "Length", "Status"]}>
                  {history.map((r) => (
                    <tr key={`${r.leave_type}-${r.start_date}`}>
                      <td className="font-medium">{label(r.leave_type)}</td>
                      <td className="whitespace-nowrap">{formatDate(r.start_date)}</td>
                      <td className="whitespace-nowrap">{formatDate(r.end_date)}</td>
                      <td className="whitespace-nowrap">{days(r.days)}</td>
                      <td>
                        <Badge
                          tone={
                            r.status === "APPROVED"
                              ? "good"
                              : r.status === "PENDING"
                                ? "warn"
                                : "neutral"
                          }
                        >
                          {label(r.status)}
                        </Badge>
                      </td>
                    </tr>
                  ))}
                </Table>
              ) : (
                <EmptyState title="No leave taken this year" />
              )}
            </Card>
          </div>
        )}
      </Async>
    </div>
  );
}
