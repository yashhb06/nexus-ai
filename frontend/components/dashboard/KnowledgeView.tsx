"use client";

import { Async, Badge, Card, EmptyState, PageHeader, Table } from "@/components/common/ui";
import { useApi } from "@/hooks/useApi";
import { formatDate } from "@/lib/format";
import type { KnowledgeDocument } from "@/types/api";

export function KnowledgeView() {
  const library = useApi<{ count: number; documents: KnowledgeDocument[] }>("/knowledge/documents");
  return (
    <div className="mx-auto max-w-6xl p-5 lg:p-8">
      <PageHeader
        title="Knowledge Base"
        description="Policies the assistant answers from. All are fictional demonstration documents."
      />
      <Async state={library} rows={6}>
        {({ documents }) =>
          documents.length ? (
            <div className="space-y-5">
              {(["HR", "IT"] as const).map((department) => {
                const items = documents.filter((d) => d.department === department);
                return (
                  <Card key={department}>
                    <h2 className="mb-3 font-semibold">
                      {department} documents{" "}
                      <span className="text-muted font-normal">({items.length})</span>
                    </h2>
                    <Table columns={["Title", "Category", "Version", "Effective", "Format", "Status"]}>
                      {items.map((d) => (
                        <tr key={d.id}>
                          <td className="min-w-56 font-medium">{d.title}</td>
                          <td className="whitespace-nowrap">{d.category}</td>
                          <td>{d.version}</td>
                          <td className="whitespace-nowrap">{formatDate(d.effective_date)}</td>
                          <td>{d.source_filename.split(".").pop()?.toUpperCase()}</td>
                          <td>
                            {d.status === "indexed" ? (
                              <Badge tone="good">Indexed, {d.chunk_count} passages</Badge>
                            ) : (
                              <Badge tone="warn">Needs re-indexing</Badge>
                            )}
                          </td>
                        </tr>
                      ))}
                    </Table>
                  </Card>
                );
              })}
            </div>
          ) : (
            <Card>
              <EmptyState title="No documents have been added">
                Run <code>python scripts/ingest_documents.py</code> to load them.
              </EmptyState>
            </Card>
          )
        }
      </Async>
    </div>
  );
}
