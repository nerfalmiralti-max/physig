"use client";

import { useState } from "react";
import s from "./hardware.module.css";

const parts = [
  { name: "3D-printed frame", note: "A rigid support would hold the pivot and release assembly in a fixed position.", x: 106, y: 54, path: "M106 54H151L180 83" },
  { name: "Pendulum thread", note: "A light, low-stretch thread would connect the bob to the fixed pivot.", x: 407, y: 151, path: "M407 151H364L333 169" },
  { name: "M14 pendulum bob", note: "The suspended mass would trace the swing. Its shape and visibility still need a tracking test.", x: 330, y: 321, path: "M330 321L291 282" },
  { name: "3D-printed release", note: "The planned arm would hold the bob to one side and withdraw at the start of a trial.", x: 227, y: 188, path: "M227 188L244 206V254" },
  { name: "MG90S 180° servo", note: "The servo would move the release arm. Its travel rating does not specify a pendulum release angle.", x: 98, y: 225, path: "M98 225H137L183 256" },
  { name: "ESP32", note: "The controller would receive the button event and issue a movement command to the servo.", x: 147, y: 425, path: "M147 425V385" },
  { name: "Push button", note: "A physical trigger would initiate the release sequence without touching the pendulum.", x: 45, y: 392, path: "M45 392H71L97 364" },
  { name: "470 µF capacitor", note: "A proposed supply buffer for short changes in load. Its performance needs measurement.", x: 250, y: 399, path: "M250 399L206 355" },
  { name: "External 5 V power", note: "The planned external supply would power the apparatus independently of the recording phone.", x: 45, y: 269, path: "M45 269V303" },
  { name: "Smartphone tripod", note: "A separate tripod would keep the camera still and facing the swing plane during each recording.", x: 624, y: 254, path: "M624 254H605L577 281" },
];

const number = (index: number) => String(index + 1).padStart(2, "0");

function Drawing({ selected }: { selected: number }) {
  const part = (index: number) => selected === index ? s.highlight : s.component;
  return <svg viewBox="0 0 672 460" fill="none" strokeWidth="1.4" strokeLinejoin="round"
    strokeLinecap="round" role="img" aria-label="Concept drawing. A stationary frame suspends a bob held by a servo release. A button, controller and power unit sit below. A tripod holds a separate phone.">
    <defs>
      <pattern id="section-hatch" width="5" height="5" patternUnits="userSpaceOnUse">
        <path d="M0 5L5 0" stroke="currentColor" strokeWidth="1" opacity=".5"/>
      </pattern>
      <pattern id="board-pins" width="6" height="6" patternUnits="userSpaceOnUse">
        <circle cx="3" cy="3" r="1" fill="currentColor"/>
      </pattern>
    </defs>
    <g stroke="#605975" strokeWidth="1">
      <path d="M126 370H475M516 385H641M372 41V329M178 27V397" strokeDasharray="9 5 2 5"/>
      <path d="M520 115H640M520 115V385M640 115V385" strokeDasharray="2 8"/>
      <path d="M372 86L468 270M276 270A207.5 207.5 0 0 0 468 270" stroke="#ada0cb" strokeDasharray="6 5"/>
      <path d="M372 153A67 67 0 0 1 341 145" stroke="#c2aaff"/>
      <circle cx="468" cy="270" r="14"/><circle cx="372" cy="293.5" r="14"/>
      <path d="M497 86V294M489 86H504M489 294H504M490 294H385M490 86H405" strokeDasharray="4 4"/>
    </g>
    <g fill="#b9accf" fontSize="16" fontFamily="var(--mono)">
      <text x="347" y="172">θ</text><text x="480" y="196">L</text>
      <text x="536" y="105" fontSize="13" letterSpacing="2">CAMERA</text>
    </g>
    <g className={part(0)}>
      <path d="M142 350L165 336H460L437 350Z" fill="var(--face)"/>
      <path d="M142 350H437V363H142ZM437 350L460 336V349L437 363Z" fill="var(--side)"/>
      <path d="M165 347V70L179 62H201V339L187 347Z" fill="var(--side)"/>
      <path d="M165 70H187V347H165Z" fill="var(--face)"/>
      <path d="M171 76V335M181 76V335M164 348L212 348L187 321V344" strokeWidth="1"/>
      <path d="M152 60L168 50H410L394 60Z" fill="var(--face)"/>
      <path d="M394 60L410 50V69L394 79Z" fill="var(--side)"/>
      <path d="M152 60H394V79H152Z" fill="var(--face)"/>
      <path d="M159 65H387M159 74H387M188 118L227 79H239L188 130Z"/>
      <path d="M195 120L237 79H227L195 111ZM151 352H425V361H151Z" fill="url(#section-hatch)" stroke="none"/>
      <path d="M361 58H383V85L372 96L361 85Z" fill="var(--side)"/>
      <circle cx="372" cy="86" r="6"/><circle cx="177" cy="69" r="4"/><circle cx="177" cy="69" r="1"/>
    </g>
    <g className={part(1)}><path d="M372 86L276 270" strokeWidth={selected === 1 ? 4 : 2}/><circle cx="372" cy="86" r="2.5" fill="currentColor"/></g>
    <g className={part(2)}>
      <path d="M258 265L265 252H283L294 264V278L283 287H266L258 275Z" fill="var(--side)"/>
      <path d="M258 265L266 253H283L291 265L283 278H266Z" fill="var(--face)"/>
      <circle cx="274.5" cy="265" r="7" fill="var(--side)"/>
      <path d="M266 278V287M283 278V287M291 265L294 264" />
    </g>
    <path d="M166 370H150V291Q150 277 166 277H190M65 310H95Q106 310 106 325V351" stroke="#af9ed6" strokeDasharray="4 3"/>
    <g className={part(4)}>
      <path d="M163 243L174 236H215L222 244V275L214 282H163Z" fill="var(--side)"/>
      <path d="M163 243H214V282H163Z" fill="var(--face)"/>
      <path d="M154 249H222V255H154ZM167 264H182M167 269H182M167 274H182" fill="var(--side)"/>
      <circle cx="203" cy="263" r="12" fill="var(--side)"/>
    </g>
    <g className={part(3)}>
      <path d="M202 257H232L240 264H251V249H258V282H250V271H234L228 267H202Z" fill="var(--face)"/>
      <circle cx="203" cy="262" r="4"/><path d="M214 262H226M254 254V279"/>
    </g>
    <path d="M74 358L97 343H228L206 390H74Z" fill="#1a1926" stroke="#766d8e"/>
    <path d="M74 358H222L238 343V374L222 390M222 358V390M103 368H131M106 375H130M177 365H208M177 370H198" stroke="#6a6084"/>
    <g className={part(5)}>
      <rect x="119" y="347" width="63" height="36" rx="3" fill="var(--face)"/>
      <path d="M121 348H180V353H121ZM121 377H180V382H121Z" fill="url(#board-pins)" stroke="none"/>
      <rect x="136" y="354" width="25" height="21" fill="var(--side)"/>
      <path d="M166 356H179V373H166M119 361H126V371H119M140 359H156M140 363H153M140 367H148"/>
    </g>
    <g className={part(6)}>
      <path d="M84 352H110V367H84Z" fill="var(--face)"/>
      <path d="M89 345H105V356C105 362 89 362 89 356Z" fill="var(--side)"/>
      <ellipse cx="97" cy="345" rx="8" ry="4" fill="var(--face)"/>
    </g>
    <g className={part(7)}>
      <path d="M194 326H214V350C214 359 194 359 194 350Z" fill="var(--side)"/>
      <ellipse cx="204" cy="326" rx="10" ry="5" fill="var(--face)"/>
      <path d="M199 326H209M204 324V328M209 332V352"/>
    </g>
    <g className={part(8)}>
      <path d="M25 300H67L76 293H35ZM67 300L76 293V320L67 327Z" fill="var(--side)"/>
      <rect x="25" y="300" width="42" height="27" fill="var(--face)"/>
      <text x="34" y="318" stroke="none" fill="currentColor" fontSize="13" fontFamily="var(--mono)">5 V</text>
    </g>
    <g className={part(9)}>
      <path d="M576 211V284L529 382H538L574 304V377H581V304L621 382H630L583 284V211Z" fill="var(--side)"/>
      <path d="M556 326H603M572 261H588V283H572ZM542 351L549 355M610 354L616 351" fill="var(--face)"/>
      <path d="M564 202H595V224H564ZM550 188H609V205H550Z" fill="var(--side)"/>
      <rect x="551" y="137" width="57" height="68" rx="6" fill="var(--face)"/>
      <rect x="556" y="142" width="47" height="56" rx="3" fill="var(--side)"/>
      <circle cx="565" cy="151" r="5"/><circle cx="565" cy="164" r="4"/>
      <path d="M523 382H544M614 382H635M571 377H585"/>
    </g>
    {parts.map((item, i) => <path key={item.name} d={item.path} stroke={selected === i ? "#d9caff" : "#8a819f"} strokeWidth={selected === i ? 2 : 1}/>)}
  </svg>;
}

export default function Assembly() {
  const [selected, select] = useState(3);
  return <section className={s.assembly} aria-label="Conceptual apparatus drawing">
    <div className={s.sheet}>
      <div className={s.meta}><span>Assembly concept</span><span>Not to scale</span></div>
      <div className={s.diagram}>
        <Drawing selected={selected}/>
        {parts.map((part, i) => <button key={part.name} type="button" aria-label={"Locate " + part.name} aria-pressed={selected === i}
          onClick={() => select(i)} style={{ left: part.x / 672 * 100 + "%", top: part.y / 460 * 100 + "%" }}>
          {number(i)}
        </button>)}
      </div>
      <div className={s.caption} aria-live="polite" aria-atomic="true">
        <strong>{number(selected)} · {parts[selected].name}</strong>
        <p>{parts[selected].note}</p>
      </div>
    </div>
    <div className={s.index}>
      <h2>Planned components</h2>
      {parts.map((part, i) => <button key={part.name} aria-label={part.name} aria-pressed={selected === i}
        onClick={() => select(i)}><span>{number(i)}</span>{part.name}</button>)}
    </div>
  </section>;
}
