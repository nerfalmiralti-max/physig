"use client";

// Adapted from the React Bits BranchedMenu supplied with the design brief.
// Keep native links, the project's inline icons and the URL as the selection state.
import Link from "next/link";
import { useId, useState } from "react";
import { Icon } from "./instruments";
import "./branched-menu.css";

const sections = [
  { name: "Workspace", pages: [
    ["/", "Overview", "home"], ["/lab", "Laboratory", "scope"],
    ["/simulation", "Simulator", "wave"], ["/experiments", "Experiments", "library"],
  ] },
  { name: "Resources", pages: [
    ["/research", "Research", "trend"], ["/hardware", "Lab-01", "hardware"],
    ["/docs", "Documentation", "book"],
  ] },
] as const;
export const routes = [...sections[0].pages, ...sections[1].pages];

const row = 44;
const end = (index: number) => row * (index + .5);
const branch = (index: number) => `V${end(index)-10}a10 10 0 0 0 10 10h8`;

export default function BranchedMenu({ path, close }: { path: string; close: () => void }) {
  const prefix = useId();
  const [folded, setFolded] = useState<boolean[]>([]);
  return <nav className="branched" aria-label="Main navigation">
    {sections.map(({ name, pages }, i) => {
      const active = pages.findIndex(([href]) => href === path);
      const id = prefix + i;
      const open = !folded[i];
      return <div key={name} className="branch-section" data-current={active >= 0}>
        <button type="button" className="branch-head" aria-expanded={open} aria-controls={id}
          onClick={() => setFolded(prev => sections.map((_, n) => n === i ? !prev[n] : !!prev[n]))}>
          {name}
          <svg width="13" height="13" viewBox="0 0 16 16" aria-hidden="true">
            <path d="m4 6 4 4 4-4" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round"/>
          </svg>
        </button>
        <div id={id} className="branch-body">
          <div className="branch-fold"><div className="branch-tree">
            <svg className="branch-lines" width="34" height={row * pages.length} fill="none"
              aria-hidden="true" strokeWidth="1.5" strokeLinecap="round">
              <path stroke="var(--branch-line)" d={`M9 0V${end(pages.length-1)-10}`}/>
              {pages.map(([href], n) =>
                <path key={href} stroke="var(--branch-line)" d={`M9 ${end(n)-10}${branch(n)}`}/>)}
              {pages.map(([href], n) =>
                <path key={href} className="branch-reach" d={`M9 0${branch(n)}`} pathLength="1"
                  strokeDasharray="1" strokeDashoffset={active === n ? 0 : 1}/>)}
            </svg>
            {pages.map(([href, label, icon]) =>
              <Link prefetch={false} key={href} href={href} onClick={close} title={label}
                aria-current={path === href ? "page" : undefined}>
                <Icon name={icon} size={17}/><span>{label}</span>
              </Link>)}
          </div></div>
        </div>
      </div>;
    })}
  </nav>;
}
