import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "AI Concierge — Property Assistant",
  description:
    "An AI concierge for hotels, student accommodation, and letting agents. Turn enquiries into bookings.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body>{children}</body>
    </html>
  );
}
