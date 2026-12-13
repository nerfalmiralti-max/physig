"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { useExperiment } from "./experiment-session";
import { Icon, Mark } from "./instruments";
import { Health, Palette, type Command } from "./chrome";
import { exportAnalysis } from "./report-export";
import BranchedMenu, { routes } from "./branched-menu";

export default function ApplicationShell({children}: {children: ReactNode}) {
  const path = usePathname();
  const router = useRouter();
  const [compact, setCompact] = useState(false);
  const [menu, setMenu] = useState(false);
  const [palette, setPalette] = useState(false);
  const menuButton = useRef<HTMLButtonElement>(null);
  const dismissButton = useRef<HTMLButtonElement>(null);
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
  useEffect(()=>{
    if (!menu) return;
    dismissButton.current?.focus({preventScroll:true});
    const desktop = window.matchMedia("(min-width:931px)");
    const closeDrawer = () => setMenu(false);
    desktop.addEventListener("change", closeDrawer);
    return () => desktop.removeEventListener("change", closeDrawer);
  },[menu]);

  function dismiss() {
    setMenu(false);
    menuButton.current?.focus();
  }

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

  const links = <BranchedMenu path={path} close={()=>setMenu(false)}/>;
  const brand = <Link className="brand" href="/" aria-label="PHYSIQ overview" onClick={()=>setMenu(false)}><Mark/><span>PHYSIQ</span></Link>;
  const commandButton = <button className="command-key" onClick={()=>setPalette(true)} aria-label="Open command palette" title="Commands (Ctrl or Command + K)"><Icon name="command" size={15}/><kbd>K</kbd></button>;
  const menuToggle = <button className="menu-toggle" ref={menuButton} onClick={()=>setMenu(true)} aria-controls="site-rail" aria-expanded={menu} aria-label="Open navigation"><Icon name="menu"/></button>;

  return <div className={["application","work-shell",home?"home-shell":"",compact?"compact":"",focused?"focused":"",menu?"show-menu":""].join(" ")}>
    <a className="skip" href="#content">Skip to content</a>
      <aside className="rail" id="site-rail">
        <div className="rail-top">
          {brand}
          <button type="button" className="drawer-close" ref={dismissButton} onClick={dismiss} aria-label="Close navigation">
            <svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true"><path d="M4 4l10 10M4 14L14 4" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round"/></svg>
          </button>
        </div>
        {links}
        <button className="rail-collapse" onClick={collapse} title={compact?"Expand sidebar":"Collapse sidebar"} aria-label={compact?"Expand sidebar":"Collapse sidebar"}><Icon name="panel"/><span>Collapse sidebar</span></button>
      </aside>
      <header className="workbar">{menuToggle}{home ? <div className="overview-title">{brand}<strong>Overview</strong></div> : <strong>{title}</strong>}
        {exp.name && <Link className="current-run" href="/lab" title={exp.name}><Icon name="file" size={14}/>{exp.name}</Link>}
        {!home && <Health/>}
        {lab && <button className="subtle" aria-pressed={focused} onClick={()=>exp.setFocus(!focused)} title="Toggle focus mode"><Icon name="focus" size={16}/>{focused?"Exit focus":"Focus mode"}</button>}
        {commandButton}
      </header>
    {menu && <button className="nav-dismiss" aria-label="Dismiss menu" tabIndex={-1} onClick={dismiss}/>}
    <main id="content" className={home?"overview-body":"route-body"} key={path}>{children}</main>
    {exp.notice && <div className="workspace-notice" role="status">{exp.notice}<button aria-label="Dismiss notice" onClick={()=>exp.setNotice("")}>×</button></div>}
    {palette && <Palette commands={commands} close={()=>setPalette(false)}/>}
  </div>;
}
