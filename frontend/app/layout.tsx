import type { Metadata } from "next";
import "@fontsource/inter/400.css";
import "@fontsource/inter/500.css";
import "@fontsource/inter/600.css";
import "@fontsource/inter/700.css";
import "./globals.css";
import { Providers } from "@/components/shared/providers";
import { AppShellGate } from "@/components/shell/app-shell-gate";

export const metadata: Metadata = {
  title: {
    default: "FinSight AI · Merchant Financial Intelligence",
    template: "%s · FinSight AI",
  },
  description: "Simulated merchant financial intelligence, settlement reconciliation and AI-assisted insights.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>
        <Providers>
          <AppShellGate>{children}</AppShellGate>
        </Providers>
      </body>
    </html>
  );
}
