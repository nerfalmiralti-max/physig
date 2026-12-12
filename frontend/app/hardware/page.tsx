import Link from "next/link";
import Assembly from "./assembly";
import s from "./hardware.module.css";

export const metadata = {
  title: "PHYSIQ Lab-01 Mini",
  description: "Explore the planned pendulum release apparatus and the proposed comparison with manual releases.",
};

export default function Hardware() {
  return <div className={s.hardware}>
    <header>
      <div><h1>PHYSIQ <span>Lab-01 Mini</span></h1>
        <p>A proposed pendulum rig for studying how the release affects repeatability.</p></div>
      <span className={s.status}>Concept · Assembly unverified</span>
    </header>
    <Assembly/>
    <section className={s.protocol}>
      <div><span className="kicker">Proposed experiment</span>
        <h2>Manual vs. servo release</h2>
        <Link href="/docs#recording">Recording protocol →</Link>
      </div>
      <div>
        <p>The release arm would move clear of the bob at a chosen starting angle. The question is whether that gives more consistent starts than letting go by hand. Servo vibration or contact with the moving bob could introduce a new bias.</p>
        <p>Alternate manual and servo trials at each target angle. Keep the length, camera and pivot fixed. Independently mark the release angle and compare its spread and the estimated initial angular velocity across repeated trials. Record failed releases too.</p>
        <p>No physical trial results or verified device connection are available. The <Link href="/lab">laboratory</Link> works from video without this apparatus.</p>
      </div>
    </section>
  </div>;
}
