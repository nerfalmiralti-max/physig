"use client";
import { useState } from "react";
import { Icon } from "./instruments";
const stages = [
  ["Video","Fixed-camera recording","Select the suspension point in a level, stationary view of a single planar pendulum. The decoded pixels and recording clock define the coordinate system.","O = (x₀, y₀)","scope"],
  ["Perception","Learned bob detection","A trained patch SVM scores candidate image regions. The tracker checks motion against past frames and flags missing observations.","f(x) = wᵀx + b","scan"],
  ["Trajectory","Angles from pixels","The displacement of the bob relative to the pivot gives a timestamped angle from downward vertical. Missing detections remain gaps.","θ = atan2(x − x₀, y − y₀)","wave"],
  ["Models","Compare three equations","The engine fits small-angle, ideal nonlinear and damped nonlinear candidates. A chronological validation segment can support multiple explanations.","θ̈ + cθ̇ + k sin θ = 0","equation"],
  ["Prediction","Test the next swing","The fitted equation generates a forecast independently of the held-out angles. The final fifth of the recording supplies observations for scoring.","RMSE = √mean[(θ − θ̂)²]","trend"],
  ["Reliability","Interpret the evidence","Coefficient ranges depend on timing, geometry and the admissible models. Inferring gravity and length separately requires external calibration.","k = g / L","scope"],
] as const;
export default function Method() {
  const [step,setStep]=useState(0);
  const [label,title,description,equation]=stages[step];
  return <>
    <section id="method" className="method section-wrap" aria-labelledby="research-title">
      <div className="section-intro"><div><span className="kicker"><i/>Research &amp; methodology</span><h2 id="research-title">Inside the method<span>.</span></h2></div></div>
      <div className="method-tabs" aria-label="Scientific workflow">{stages.map(([name,,,,icon],i)=><button aria-pressed={step===i} key={name} onClick={()=>setStep(i)}><Icon name={icon}/>{name}<small>{String(i+1).padStart(2,"0")}</small></button>)}</div>
      <div className="method-read" key={step}><div className="method-math" aria-label={label+" notation"}>{equation}</div><article><h3>{title}</h3><p>{description}</p></article></div>
      <details className="evidence"><summary>Validation evidence and limitations</summary><p>On the locked synthetic evaluation, 124 of 180 supported trajectories received a restoring-coefficient interval. Of those intervals, 116 contained the generating value. The software tests check reproducibility and behavior. Accuracy on independently recorded physical experiments remains open.</p></details>
    </section>
    <section id="documentation" className="documentation section-wrap" aria-labelledby="docs-title"><div><span className="kicker"><i/>Reference</span><h2 id="docs-title">Documentation<span>.</span></h2></div>
    <div className="doc-list">{[
      ["Recording protocol","Camera placement, timing and manual reference measurements.","REAL_WORLD_PROTOCOL.md"],
      ["Pendulum equations","Model assumptions, identifiable parameters and units.","PHYSICS.md"],
      ["Uncertainty study","Synthetic benchmark design, coverage and known failures.","UNCERTAINTY.md"]
    ].map(([name,note,path])=><a key={path} href={"https://github.com/nerfalmiralti-max/physig/blob/main/docs/"+path}><Icon name="book"/><div><strong>{name}</strong><small>{note}</small></div><Icon name="external"/></a>)}</div></section>
  </>;
}
