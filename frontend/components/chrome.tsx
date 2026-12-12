"use client";
import { useEffect, useRef, useState } from "react";
import { Icon } from "./instruments";
import { apiOrigin } from "./analysis-client";

export type Command = { label: string; icon: string; run: () => void };
export function Health() {
  const [attempt,setAttempt]=useState(0);
  const [state,setState]=useState<"checking"|"slow"|"online"|"offline">("checking");
  useEffect(()=>{
    const controller=new AbortController();
    const origin=apiOrigin();
    setState("checking");
    if(!origin){setState("offline");return;}
    const slow=window.setTimeout(()=>setState("slow"),6000);
    const timeout=window.setTimeout(()=>controller.abort(),120000);
    let mounted=true;
    fetch(origin+"/health",{signal:controller.signal,cache:"no-store"}).then(async r=>{
      if(!r.ok || (await r.json()).status!=="ok") throw new Error();
      if(mounted)setState("online");
    }).catch(()=>{if(mounted)setState("offline");}).finally(()=>{clearTimeout(slow);clearTimeout(timeout);});
    return ()=>{mounted=false;controller.abort();clearTimeout(slow);clearTimeout(timeout);};
  },[attempt]);
  return <div className="health" aria-live="polite"><i data-state={state}/><span>{({checking:"Checking analysis service",slow:"Waiting for the analysis service",online:"Analysis service online",offline:"Analysis service unavailable"})[state]}</span>{state==="offline"&&<button onClick={()=>setAttempt(n=>n+1)}>Retry</button>}</div>;
}

export function Palette({commands,close}:{commands:Command[];close:()=>void}) {
  const dialog=useRef<HTMLDialogElement>(null);
  const [query,setQuery]=useState("");
  const [index,setIndex]=useState(0);
  const matches=commands.filter(c=>c.label.toLowerCase().includes(query.trim().toLowerCase()));
  const selected=Math.min(index,Math.max(0,matches.length-1));
  useEffect(()=>{
    const element=dialog.current;
    const previous=document.activeElement;
    element?.showModal();
    return ()=>{element?.close();if(previous instanceof HTMLElement)previous.focus({preventScroll:true});};
  },[]);
  function choose(c:Command){close();requestAnimationFrame(c.run);}
  return <dialog className="palette" ref={dialog} aria-labelledby="command-title" onCancel={close}
    onClick={e=>{if(e.target===dialog.current)close();}}><div>
    <header><h2 id="command-title">Commands</h2><button onClick={close} aria-label="Close commands">Esc</button></header>
    <input autoFocus type="search" aria-label="Search commands" placeholder="Find an action…" value={query}
      onChange={e=>{setQuery(e.target.value);setIndex(0);}}
      onKeyDown={e=>{if(e.key==="ArrowDown"||e.key==="ArrowUp"){e.preventDefault();setIndex(Math.max(0,Math.min(matches.length-1,selected+(e.key==="ArrowDown"?1:-1))));}
        if(e.key==="Enter" && matches[selected]){e.preventDefault();choose(matches[selected]);}}}/>
    <div className="palette-list">{matches.map((c,i)=><button key={c.label} className={i===selected?"chosen":""} onPointerEnter={()=>setIndex(i)} onClick={()=>choose(c)}><Icon name={c.icon}/>{c.label}<span>↵</span></button>)}{!matches.length&&<p>No matching commands.</p>}</div></div></dialog>;
}
