export function formatDate(value: string): string {
  const date = new Date(value.length === 10 ? `${value}T00:00:00` : value);
  return date.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
}

export function formatTime(value: string): string {
  return new Date(value).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" });
}

/** "IN_PROGRESS" becomes "In progress". Acronyms keep their capitals. */
export function label(value: string): string {
  const text = value.replaceAll("_", " ").toLowerCase();
  return (text.charAt(0).toUpperCase() + text.slice(1)).replace(/\b(hr|it)\b/gi, (m) =>
    m.toUpperCase(),
  );
}

export function days(count: number): string {
  return `${count} ${count === 1 ? "day" : "days"}`;
}

/** Plain text for copying or speech: no Markdown marks or citation numbers. */
export function plainText(markdown: string): string {
  return markdown
    .replace(/\s*\[\d+\]/g, "")
    .replace(/\*\*|`|^#+\s/gm, "")
    .replace(/^- /gm, "")
    .trim();
}

const TOOL_LABELS: Record<string, string> = {
  get_employee_profile: "Employee profile",
  get_employee_department: "Department",
  get_employee_manager: "Reporting manager",
  get_leave_balance: "Leave balance",
  get_leave_history: "Leave history",
  get_holiday_calendar: "Holiday calendar",
  get_assigned_assets: "Assigned devices",
  get_asset_status: "Device status",
  get_open_it_tickets: "Open IT tickets",
  get_ticket_history: "Ticket history",
  create_support_ticket: "Create ticket",
};
export const toolLabel = (name: string) => TOOL_LABELS[name] ?? name;
