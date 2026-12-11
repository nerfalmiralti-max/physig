import type { Metadata } from "next";
import type { ReactNode } from "react";
import "./globals.css";

export const metadata: Metadata = {
  title: "PHYSIQ · Pendulum laboratory",
  description: "Track a pendulum on video, compare equations, and test their predictions on held-out motion.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return <html lang="en"><body>{children}</body></html>;
}
