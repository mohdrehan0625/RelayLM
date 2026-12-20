import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "RelayLM — Move between models without losing the thread",
  description: "Prompt optimization, smart document context, context pruning, and cross-model handoff.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}