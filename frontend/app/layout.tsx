import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "NEXUS AI", template: "%s · NEXUS AI" },
  description: "One intelligent assistant for every employee.",
  icons: { icon: "/icon.svg" },
};
export const viewport: Viewport = { themeColor: "#0a1226" };

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
