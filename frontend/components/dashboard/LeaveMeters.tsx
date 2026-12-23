import { days, label } from "@/lib/format";
import type { LeaveType } from "@/types/api";

/** Days remaining per leave type. One hue: the labels carry identity, not colour. */
export function LeaveMeters({ breakdown }: { breakdown: LeaveType[] }) {
  return (
    <ul className="space-y-4">
      {breakdown.map((leave) => (
        <li key={leave.leave_type}>
          <div className="mb-1.5 flex items-baseline justify-between text-sm">
            <span className="font-medium">{label(leave.leave_type)}</span>
            <span className="text-muted">
              <strong className="text-ink font-semibold">{leave.remaining}</strong> of{" "}
              {days(leave.entitled)} left
            </span>
          </div>
          <div
            role="meter"
            aria-label={`${label(leave.leave_type)} leave remaining`}
            aria-valuemin={0}
            aria-valuemax={leave.entitled}
            aria-valuenow={leave.remaining}
            title={`${days(leave.used)} used, ${days(leave.remaining)} left`}
            className="bg-accent-soft h-2 rounded-full"
          >
            <div
              className="bg-accent h-full rounded-full"
              style={{ width: `${leave.entitled ? (leave.remaining / leave.entitled) * 100 : 0}%` }}
            />
          </div>
        </li>
      ))}
    </ul>
  );
}
