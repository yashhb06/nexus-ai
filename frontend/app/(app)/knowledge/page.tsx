import type { Metadata } from "next";
import { KnowledgeView } from "@/components/dashboard/KnowledgeView";

export const metadata: Metadata = { title: "Knowledge Base" };

export default function Page() {
  return <KnowledgeView />;
}
