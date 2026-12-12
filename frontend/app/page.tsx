import Link from "next/link";
import { Icon } from "../components/instruments";
import { Health } from "../components/chrome";
import Method from "../components/method";
import MotionPlate from "../components/motion-plate";
import DotBackdrop from "../components/dot-field";

export const metadata = {title: "Spatial intelligence · PHYSIQ"};

export default function Overview() {
  return <>
      <section id="overview" className="hero">
        <DotBackdrop/>
        <div className="hero-inner">
          <div className="hero-copy"><div className="hero-label"><svg width="23" height="13" viewBox="0 0 23 13" fill="none" aria-hidden="true"><path d="M0 7h4l3-5 4 10 4-9 3 4h5" stroke="currentColor" strokeWidth="1.5"/></svg>Spatial intelligence</div>
          <h1>From motion<br/>to <em>mathematics.</em></h1>
          <p>Track a pendulum on video, compare equations for its motion, and predict its next swing.</p>
          <div className="hero-actions"><Link className="primary-action" href="/lab">Launch laboratory <Icon name="arrow" size={17}/></Link><Link className="text-action" href="/simulation">Open simulator <span aria-hidden="true">↘</span></Link></div>
          <Health/></div>
          <div className="instrument-wrap"><MotionPlate/></div>
        </div>
      </section>
      <Method/>
      <footer className="site-footer"><div className="footer-inner"><span>Single-plane pendulum analysis</span><Link href="/docs">Recording guide →</Link></div></footer>
    </>;
}
