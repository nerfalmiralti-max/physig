import Link from "next/link";
import { Icon } from "../components/instruments";
import { Health } from "../components/chrome";
import Method from "../components/method";
import MotionPlate from "../components/motion-plate";
import DotBackdrop from "../components/dot-field";

export const metadata = {title: "Pendulum analysis · PHYSIQ"};

export default function Overview() {
  return <>
      <section id="overview" className="hero">
        <DotBackdrop/>
        <div className="hero-inner">
          <div className="hero-copy"><div className="hero-label">Pendulum analysis</div>
          <h1>From video<br/>to <em>equations.</em></h1>
          <p>Track a pendulum, compare three models and test their predictions against the next swing.</p>
          <div className="hero-actions"><Link className="primary-action" href="/lab">Launch laboratory <Icon name="arrow" size={17}/></Link><Link className="text-action" href="/simulation">Open simulator <Icon name="play" size={14}/></Link></div>
          <Health/></div>
          <div className="instrument-wrap"><MotionPlate/></div>
        </div>
      </section>
      <Method/>
      <footer className="site-footer"><div className="footer-inner"><span>Single-plane pendulum analysis</span><Link href="/docs">Recording guide →</Link></div></footer>
    </>;
}
