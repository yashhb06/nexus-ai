export interface CurrentUser {
  employee_id: string;
  full_name: string;
  role: "employee" | "manager" | "admin";
}

export interface Employee {
  employee_id: string;
  full_name: string;
  email: string;
  job_title: string;
  department: string;
  location: string;
  hire_date: string;
  manager: { has_manager: boolean; full_name: string | null; job_title: string | null };
}

export interface LeaveType {
  leave_type: string;
  entitled: number;
  used: number;
  remaining: number;
}

export interface LeaveRecord {
  leave_type: string;
  start_date: string;
  end_date: string;
  days: number;
  status: string;
}

export interface LeaveOverview {
  balance: { year: number; total_leave_remaining: number; breakdown: LeaveType[] };
  history: LeaveRecord[];
  holidays: { date: string; weekday: string; name: string; optional: boolean }[];
}

export interface AssetList {
  count: number;
  assets: {
    asset_tag: string;
    asset_type: string;
    model: string;
    status: string;
    assigned_on: string;
    warranty_until: string;
  }[];
}

export type TicketStatus = "OPEN" | "IN_PROGRESS" | "RESOLVED" | "CLOSED";

export interface Ticket {
  ticket_id: string;
  category: string;
  subject: string;
  description: string;
  priority: string;
  status: TicketStatus;
  created_at: string;
  updated_at: string;
}

export interface TicketList {
  count: number;
  tickets: Ticket[];
}

export interface KnowledgeDocument {
  id: number;
  title: string;
  department: "HR" | "IT";
  category: string;
  source_filename: string;
  version: string;
  effective_date: string;
  chunk_count: number;
  status: "indexed" | "needs_reindex";
}

export interface Citation {
  number: number;
  title: string;
  department: string;
  section: string | null;
  page: number | null;
  version: string;
  effective_date: string;
  source_filename: string;
  excerpt: string;
}

export interface ToolActivity {
  name: string;
  status: "success" | "error";
  duration_ms: number;
}

export interface ChatReply {
  message_id: number;
  conversation_id: string;
  answer: string;
  intent: string;
  outcome: string;
  citations: Citation[];
  tool_calls: ToolActivity[];
  ticket_id: string | null;
  ticket_offered: boolean;
  pii_redacted: string[];
  is_mock: boolean;
  created_at: string;
}

export type PendingStage = "offered" | "collecting" | "awaiting_confirmation" | null;

export interface ChatHistory {
  conversation_id: string | null;
  pending_stage: PendingStage;
  messages: {
    id: number;
    role: "user" | "assistant";
    content: string;
    outcome: string | null;
    citations: Citation[];
    tool_calls: ToolActivity[];
    created_at: string;
  }[];
}

export type ChatEvent =
  | { type: "step"; step: string }
  | { type: "tool"; tool: string; status: "running" | "success" | "error" }
  | { type: "message"; message: ChatReply }
  | { type: "error"; message: string };
