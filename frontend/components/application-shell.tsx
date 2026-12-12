"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { useExperiment } from "./experiment-session";
import { Icon, Mark } from "./instruments";
import { Health, Palette, type Command } from "./chrome";
import { exportAnalysis } from "./report-export";

const routes = [
  ["/", "Overview", "home"], ["/lab", "Laboratory", "scope"],
  ["/simulation", "Simulator", "wave"], ["/experiments","Experiments","library"],
  ["/research","Research","trend"], ["/hardware","Lab-01","hardware"], ["/docs","Documentation","book"],
] as const;

export default function ApplicationShell({children}: {children: ReactNode}) {
  const path = usePathname();
  const router = useRouter();
  const [compact, setCompact] = useState(false);
  const [menu, setMenu] = useState(false);
  const [palette, setPalette] = useState(false);
  const menuButton = useRef<HTMLButtonElement>(null);
  const exp = useExperiment();
  const home = path === "/";
  const lab = path === "/lab";
  const focused = lab && exp.focus;
  const title = routes.find(([route])=>route === path)?.[1];

  useEffect(()=>{
    try { setCompact(localStorage.getItem("physiq.compact")==="yes"); } catch { /* optional preference */ }
    function keyboard(e: KeyboardEvent) {
      if(e.key === "Escape") {
        setMenu(open=>{if(open)menuButton.current?.focus();return false;});
      }
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase()==="k") {
        e.preventDefault();
        if (!document.querySelector("dialog[open]:not(.palette)")) setPalette(open=>!open);
      }
    }
    document.addEventListener("keydown", keyboard);
    return ()=>document.removeEventListener("keydown",keyboard);
  },[]);
  useEffect(()=>{ setMenu(false); },[path]);

  function collapse() {
    setCompact(!compact);
    try { localStorage.setItem("physiq.compact",compact?"no":"yes"); } catch { /* optional preference */ }
  }
  const commands: Command[] = routes.map(([url,label,icon])=>({
    label:"Open "+(url==="/experiments"?"experiment library":label.toLowerCase()), icon,
    run:()=>router.push(url),
  }));
  if (!exp.phase && !exp.loading) {
    commands.push({label:"Load example",icon:"file",run:()=>{router.push("/lab");void exp.loadExample();}});
    commands.push({label:"Start new experiment",icon:"reset",run:()=>{exp.newRecording();router.push("/lab");}});
  }
  commands.push({label:focused?"Leave focus mode":"Enter focus mode",icon:"focus",run:()=>{
    exp.setFocus(!focused);router.push("/lab");
  }});
  const {result,sourceName,synthetic} = exp;
  if (result) {
    if (!exp.savedId && !exp.saving) commands.push({label:"Save experiment",icon:"file",run:exp.save});
    commands.push({label:"Export report",icon:"down",run:()=>exportAnalysis(result,sourceName,synthetic)});
    commands.push({label:"Enter presentation mode",icon:"play",run:()=>{exp.setPresenting(true);router.push("/lab");}});
  }

  const links = <nav aria-label="Main navigation">{routes.map(([url,label,icon])=>
    <Link prefetch={false} title={label} key={url} href={url} aria-current={url===path?"page":undefined}
      onClick={()=>setMenu(false)}><Icon name={icon} size={17}/><span>{label}</span></Link>)}</nav>;
  const brand = <Link className="brand" href="/" aria-label="PHYSIQ overview"><Mark/><span>PHYSIQ</span></Link>;
  const commandButton = <button className="command-key" onClick={()=>setPalette(true)} aria-label="Open command palette" title="Commands (Ctrl or Command + K)"><Icon name="command" size={15}/><kbd>K</kbd></button>;
  const menuToggle = <button className="menu-toggle" ref={menuButton} onClick={()=>setMenu(!menu)} aria-expanded={menu} aria-label={menu?"Close navigation":"Open navigation"}><Icon name="menu"/></button>;

  return <div className={["application",home?"home-shell":"work-shell",compact?"compact":"",focused?"focused":"",menu?"show-menu":""].join(" ")}>
    <a className="skip" href="#content">Skip to content</a>
    {home ? <header className="mast"><div className="mast-inner">{brand}{links}{commandButton}{menuToggle}</div></header> : <>
      <aside className="rail">
        <div className="rail-top">{brand}</div>
        {links}
        <button className="rail-collapse" onClick={collapse} title={compact?"Expand sidebar":"Collapse sidebar"} aria-label={compact?"Expand sidebar":"Collapse sidebar"}><Icon name="panel"/><span>Collapse sidebar</span></button>
      </aside>
      <header className="workbar">{menuToggle}<strong>{title}</strong>
        {exp.name && <Link className="current-run" href="/lab" title={exp.name}><Icon name="file" size={14}/>{exp.name}</Link>}
        <Health/>
        {lab && <button className="subtle" aria-pressed={focused} onClick={()=>exp.setFocus(!focused)} title="Toggle focus mode"><Icon name="focus" size={16}/>{focused?"Exit focus":"Focus mode"}</button>}
        {commandButton}
      </header>
    </>}
    {menu && <button className="nav-dismiss" aria-label="Dismiss menu" onClick={()=>setMenu(false)}/>}
    <main id="content" className={home?"overview-body":"route-body"} key={path}>{children}</main>
    {exp.notice && <div className="workspace-notice" role="status">{exp.notice}<button aria-label="Dismiss notice" onClick={()=>exp.setNotice("")}>×</button></div>}
    {palette && <Palette commands={commands} close={()=>setPalette(false)}/>}
  </div>;
}
