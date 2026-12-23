import type { Metadata } from "next";
import { AssetsView } from "@/components/dashboard/AssetsView";

export const metadata: Metadata = { title: "My Assets" };

export default function Page() {
  return <AssetsView />;
}
