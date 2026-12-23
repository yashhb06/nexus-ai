import type { Metadata } from "next";
import { LoginForm } from "@/components/layout/LoginForm";
import { LogoMark } from "@/components/common/Logo";

export const metadata: Metadata = { title: "Sign in" };

export default async function LoginPage({
  searchParams,
}: {
  searchParams: Promise<{ expired?: string }>;
}) {
  const { expired } = await searchParams;
  return (
    <main className="grid min-h-dvh lg:grid-cols-[5fr_6fr]">
      <div className="bg-navy-950 hidden flex-col justify-between p-12 text-white lg:flex">
        <div className="flex items-center gap-3">
          <LogoMark />
          <span className="text-lg font-semibold">NEXUS AI</span>
        </div>
        <div className="max-w-md">
          <p className="text-4xl leading-tight font-semibold tracking-tight">
            One intelligent assistant for every employee.
          </p>
          <p className="text-navy-300 mt-5 leading-relaxed">
            Ask about HR and IT policies, check your leave and devices, and get support by typing or
            speaking.
          </p>
        </div>
        <p className="text-navy-300 text-sm">
          Demonstration project. All people and policies are fictional.
        </p>
      </div>
      <div className="grid place-items-center p-6">
        <div className="w-full max-w-sm">
          <div className="mb-8 flex items-center gap-3 lg:hidden">
            <LogoMark />
            <span className="text-lg font-semibold">NEXUS AI</span>
          </div>
          <h1 className="text-2xl font-semibold tracking-tight">Sign in</h1>
          <p className="text-muted mt-1 mb-6 text-sm">Use your employee ID and password.</p>
          <LoginForm expired={Boolean(expired)} />
        </div>
      </div>
    </main>
  );
}
