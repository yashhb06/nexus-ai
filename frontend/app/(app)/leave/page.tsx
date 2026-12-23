import type { Metadata } from "next";
import { LeaveView } from "@/components/dashboard/LeaveView";

export const metadata: Metadata = { title: "My Leave" };

export default function Page() {
  return <LeaveView />;
}
