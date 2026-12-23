"use client";

import { Laptop, type LucideIcon, Monitor, Smartphone } from "lucide-react";
import { Async, Badge, Card, EmptyState, PageHeader } from "@/components/common/ui";
import { useApi } from "@/hooks/useApi";
import { formatDate, label } from "@/lib/format";
import type { AssetList } from "@/types/api";

const ICONS: Record<string, LucideIcon> = { Laptop, Monitor, Phone: Smartphone };

export function AssetsView() {
  const assets = useApi<AssetList>("/employee/assets");
  return (
    <div className="mx-auto max-w-6xl p-5 lg:p-8">
      <PageHeader title="My Assets" description="Company devices assigned to you." />
      <Async state={assets}>
        {({ assets }) =>
          assets.length ? (
            <ul className="grid grid-cols-1 gap-5 md:grid-cols-2">
              {assets.map((a) => {
                const Icon = ICONS[a.asset_type] ?? Laptop;
                const inWarranty = new Date(a.warranty_until) >= new Date();
                return (
                  <li key={a.asset_tag}>
                    <Card>
                      <div className="mb-5 flex items-start gap-4">
                        <Icon className="text-accent mt-0.5 size-6" aria-hidden />
                        <div className="flex-1">
                          <h2 className="font-semibold">{a.model}</h2>
                          <p className="text-muted text-sm">{a.asset_type}</p>
                        </div>
                        <Badge tone={a.status === "ASSIGNED" ? "good" : "warn"}>
                          {label(a.status)}
                        </Badge>
                      </div>
                      <dl className="grid grid-cols-3 gap-3 text-sm">
                        <div>
                          <dt className="text-muted">Asset tag</dt>
                          <dd className="font-medium">{a.asset_tag}</dd>
                        </div>
                        <div>
                          <dt className="text-muted">Assigned</dt>
                          <dd className="font-medium">{formatDate(a.assigned_on)}</dd>
                        </div>
                        <div>
                          <dt className="text-muted">
                            {inWarranty ? "Warranty until" : "Warranty ended"}
                          </dt>
                          <dd className="font-medium">{formatDate(a.warranty_until)}</dd>
                        </div>
                      </dl>
                    </Card>
                  </li>
                );
              })}
            </ul>
          ) : (
            <Card>
              <EmptyState title="No devices are assigned to you" icon={Laptop} />
            </Card>
          )
        }
      </Async>
    </div>
  );
}
