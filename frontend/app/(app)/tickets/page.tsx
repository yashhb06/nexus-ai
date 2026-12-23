import type { Metadata } from "next";
import { TicketsView } from "@/components/dashboard/TicketsView";

export const metadata: Metadata = { title: "Support Tickets" };

export default function Page() {
  return <TicketsView />;
}
