"use client";

import { Plus } from "lucide-react";
import { type FormEvent, useRef, useState } from "react";
import {
  Async,
  Button,
  Card,
  EmptyState,
  ErrorState,
  PageHeader,
  Table,
  TicketStatusBadge,
} from "@/components/common/ui";
import { FIELD } from "@/components/layout/LoginForm";
import { useApi } from "@/hooks/useApi";
import { api } from "@/lib/api";
import { formatDate, label } from "@/lib/format";
import type { Ticket, TicketList } from "@/types/api";

const CATEGORIES = [
  "HARDWARE",
  "NETWORK",
  "SOFTWARE",
  "ACCOUNT_ACCESS",
  "GENERAL_IT",
  "PAYROLL",
  "LEAVE",
  "GENERAL_HR",
];
const PRIORITIES = ["LOW", "MEDIUM", "HIGH", "URGENT"];

export function TicketsView() {
  const tickets = useApi<TicketList>("/tickets");
  const dialog = useRef<HTMLDialogElement>(null);
  const [created, setCreated] = useState<string | null>(null);
  const [selected, setSelected] = useState<Ticket | null>(null);

  return (
    <div className="mx-auto max-w-6xl p-5 lg:p-8">
      <PageHeader
        title="Support Tickets"
        description="Requests you've sent to HR and IT."
        action={
          <Button onClick={() => dialog.current?.showModal()}>
            <Plus className="size-4" aria-hidden />
            New ticket
          </Button>
        }
      />
      {created && (
        <p role="status" className="bg-good-soft text-good mb-5 rounded-lg p-4 text-sm">
          Ticket <strong>{created}</strong> has been created.
        </p>
      )}
      <Card>
        <Async state={tickets}>
          {({ tickets }) =>
            tickets.length ? (
              <Table columns={["Ticket", "Subject", "Category", "Priority", "Status", "Created"]}>
                {tickets.map((t) => (
                  <tr key={t.ticket_id}>
                    <td className="font-medium whitespace-nowrap">{t.ticket_id}</td>
                    <td className="min-w-48">
                      <button
                        type="button"
                        aria-expanded={selected?.ticket_id === t.ticket_id}
                        onClick={() => setSelected(selected?.ticket_id === t.ticket_id ? null : t)}
                        className="text-left hover:underline"
                      >
                        {t.subject}
                      </button>
                      {selected?.ticket_id === t.ticket_id && (
                        <p className="text-muted mt-2 max-w-prose whitespace-pre-wrap">
                          {t.description}
                        </p>
                      )}
                    </td>
                    <td className="whitespace-nowrap">{label(t.category)}</td>
                    <td>{label(t.priority)}</td>
                    <td>
                      <TicketStatusBadge status={t.status} />
                    </td>
                    <td className="whitespace-nowrap">{formatDate(t.created_at)}</td>
                  </tr>
                ))}
              </Table>
            ) : (
              <EmptyState title="No tickets yet">
                Create one here, or describe the problem to the AI assistant.
              </EmptyState>
            )
          }
        </Async>
      </Card>
      <dialog
        ref={dialog}
        aria-labelledby="new-ticket"
        className="backdrop:bg-navy-950/50 m-auto w-full max-w-lg rounded-xl p-6"
      >
        <NewTicketForm
          onClose={() => dialog.current?.close()}
          onCreated={(id) => {
            dialog.current?.close();
            setCreated(id);
            tickets.reload();
          }}
        />
      </dialog>
    </div>
  );
}

function NewTicketForm({
  onClose,
  onCreated,
}: {
  onClose: () => void;
  onCreated: (id: string) => void;
}) {
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    setBusy(true);
    setError(null);
    try {
      const ticket = await api<{ ticket_id: string }>("/tickets", "POST", {
        ...Object.fromEntries(new FormData(form)),
        confirmed: true, // the employee filled in and submitted this form
      });
      form.reset();
      onCreated(ticket.ticket_id);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="space-y-4">
      <h2 id="new-ticket" className="text-lg font-semibold">
        New support ticket
      </h2>
      {error && <ErrorState message={error} />}
      <div className="grid grid-cols-2 gap-4">
        <label className="text-sm font-medium">
          Category
          <select name="category" className={FIELD}>
            {CATEGORIES.map((c) => (
              <option key={c} value={c}>
                {label(c)}
              </option>
            ))}
          </select>
        </label>
        <label className="text-sm font-medium">
          Priority
          <select name="priority" defaultValue="MEDIUM" className={FIELD}>
            {PRIORITIES.map((p) => (
              <option key={p} value={p}>
                {label(p)}
              </option>
            ))}
          </select>
        </label>
      </div>
      <label className="block text-sm font-medium">
        Subject
        <input name="subject" required minLength={5} maxLength={160} className={FIELD} />
      </label>
      <label className="block text-sm font-medium">
        Description
        <textarea
          name="description"
          required
          minLength={5}
          maxLength={4000}
          rows={4}
          className={`${FIELD} py-2`}
        />
      </label>
      <p className="text-muted text-sm">
        Phone numbers, card numbers and similar details are removed before the ticket is saved.
      </p>
      <div className="flex justify-end gap-3">
        <Button variant="secondary" onClick={onClose}>
          Cancel
        </Button>
        <Button type="submit" disabled={busy}>
          {busy ? "Creating…" : "Create ticket"}
        </Button>
      </div>
    </form>
  );
}
