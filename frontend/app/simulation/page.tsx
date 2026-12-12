import type { Metadata } from "next";
import Simulator from "./simulator";

export const metadata: Metadata = {
  title: "Pendulum simulator",
  description: "Compare three pendulum equations under the same initial conditions and explore the phase trajectory.",
};

export default function SimulationPage() {
  return <Simulator />;
}
