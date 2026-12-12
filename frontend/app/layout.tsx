import type { Metadata } from "next";
import type { ReactNode } from "react";
import "./globals.css";
import "./shell.css";
import { ExperimentProvider } from "../components/experiment-session";
import ApplicationShell from "../components/application-shell";

export const metadata: Metadata = {
  title: { default: "PHYSIQ", template: "%s · PHYSIQ" },
  description: "Track a pendulum on video, compare equations, and test their predictions on held-out motion.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return <html lang="en"><body><ExperimentProvider><ApplicationShell>{children}</ApplicationShell></ExperimentProvider></body></html>;
}
