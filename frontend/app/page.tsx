"use client";
import { useEffect, useRef, useState } from "react";
import { analyze, type Analysis, type Dimensions, type Pivot } from "../components/analysis-client";
import { Icon, Mark, SetupDiagram } from "../components/instruments";
import Results, { ResultInspector, exportAnalysis } from "../components/results";
import { Header, Health, Palette, type Command } from "../components/chrome";
import { nearest } from "../components/scientific-lens";
import Method from "../components/method";
import MotionPlate from "../components/motion-plate";
import DotBackdrop from "../components/dot-field";

const maxBytes = 32 * 1024 * 1024;
const sample = "sample.webm";

export default function Laboratory() {
  const [file, setFile] = useState<File | null>(null);
  const [example, setExample] = useState(false);
  const [loading, setLoading] = useState(false);
  const [src, setSrc] = useState("");
  const [size, setSize] = useState<Dimensions | null>(null);
  const [pivot, setPivot] = useState<Pivot | null>(null);
  const [coords, setCoords] = useState(["", ""]);
  const [error, setError] = useState("");
  const [phase, setPhase] = useState("");
  const [result, setResult] = useState<Analysis | null>(null);
  const [time, setTime] = useState(0);
  const [duration, setDuration] = useState(0);
  const picker = useRef<HTMLInputElement>(null), video = useRef<HTMLVideoElement>(null);
  const controller = useRef<AbortController | null>(null);
  const sampleRequest = useRef<AbortController | null>(null);
  const [palette,setPalette] = useState(false);
  const [focus,setFocus] = useState(false);
  useEffect(()=>{
    function keyboard(e:KeyboardEvent) {
      if((e.ctrlKey||e.metaKey) && e.key.toLowerCase()==="k"){e.preventDefault();setPalette(open=>!open);}
    }
    document.addEventListener("keydown",keyboard);
    return ()=>document.removeEventListener("keydown",keyboard);
  },[]);
  const [dragging, setDragging] = useState(false);
  useEffect(() => {
    if (!file) { setSrc(""); return; }
    const objectURL = URL.createObjectURL(file);
    setSrc(objectURL);
    return () => URL.revokeObjectURL(objectURL);
  }, [file]);
  useEffect(() => () => {controller.current?.abort();sampleRequest.current?.abort();}, []);
  useEffect(() => {
    if (result) document.getElementById("results")?.focus();
  }, [result]);

  function accept(newFile: File, isExample = false) {
    if (!newFile.size || newFile.size > maxBytes) {setError("Choose a non-empty recording of up to 32 MiB."); return;}
    if (!newFile.type.startsWith("video/") && !/\.(webm|mp4|mov|mkv|avi)$/i.test(newFile.name)) {
      setError("Select an MP4, MOV, WebM, MKV or AVI recording.");return;
    }
    if (!isExample) {sampleRequest.current?.abort();setLoading(false);}
    setFile(newFile); setExample(isExample); setSrc(""); setSize(null); setPivot(null); setCoords(["",""]);
    setResult(null); setTime(0); setDuration(0); setError("");
  }
  async function loadExample() {
    const request = new AbortController();
    sampleRequest.current?.abort();
    sampleRequest.current = request;
    setLoading(true); setError("");
    try {
      const response = await fetch("/" + sample, {signal:request.signal});
      if (!response.ok) throw new Error("The example video could not be loaded. Try a local recording.");
      const bytes = await response.blob();
      if (!request.signal.aborted) accept(new File([bytes],sample,{type:"video/webm"}), true);
    } catch (e) { if (!request.signal.aborted) setError(e instanceof Error ? e.message : "Example unavailable."); }
    finally { if (!request.signal.aborted) setLoading(false); }
  }
  function choosePoint(x: number, y: number) {
    setPivot({x,y}); setCoords([String(x), String(y)]); setResult(null); setError("");
  }
  function updateCoordinate(i: number, value: string) {
    if (!size) return;
    const next = [...coords]; next[i] = value; setCoords(next); setResult(null);
    const [x,y] = next.map(Number);
    setPivot(next.every(s=>s.trim() !== "") && Number.isInteger(x) && Number.isInteger(y) && x >= 0 && y >= 0 && x < size.width && y < size.height ? {x,y} : null);
  }
  async function run() {
    if (!file || !size || !pivot || phase) return;
    const request = new AbortController();
    controller.current = request; setError(""); setPhase("Uploading recording"); setResult(null);
    try {
      const data = await analyze(file, pivot, size, request.signal, setPhase);
      if (!request.signal.aborted) setResult(data);
    } catch (e) { if (!request.signal.aborted) setError(e instanceof Error ? e.message : "Analysis failed. Retry the recording."); }
    finally { setPhase(""); }
  }
  const locked = Boolean(phase);
  const tracked = result?.trajectory[nearest(result.trajectory,time)];
  function seek(t:number) {
    setTime(t);
    if(video.current && Number.isFinite(t)) video.current.currentTime=t;
  }
  function navigate(id:string) {
    if(id!=="workspace")setFocus(false);
    requestAnimationFrame(()=>{location.hash=id;document.getElementById(id)?.scrollIntoView();});
  }
  function newRecording(){
    sampleRequest.current?.abort();setLoading(false);setFile(null);setExample(false);setSize(null);setPivot(null);
    setCoords(["",""]);setResult(null);setSrc("");setError("");setTime(0);setDuration(0);navigate("workspace");
  }
  const commands:Command[]=[
    {label:"Open laboratory",icon:"scope",run:()=>navigate("workspace")},
    {label:"Open simulation",icon:"wave",run:()=>navigate("simulation")},
    {label:"View methodology",icon:"book",run:()=>navigate("method")},
    {label:focus?"Leave focus mode":"Enter focus mode",icon:"focus",run:()=>{setFocus(!focus);navigate("workspace");}},
  ];
  if(!locked && !loading) commands.push({label:"Load example",icon:"file",run:()=>{navigate("workspace");void loadExample();}});
  if(file && !locked)commands.push({label:"Start new recording",icon:"reset",run:newRecording});
  if(result && file)commands.push({label:"Export report",icon:"down",run:()=>exportAnalysis(result,file.name,example)});
  return <div className={focus?"application focus-mode":"application"}>
    <a className="skip" href="#workspace">Skip to laboratory</a>
    <Header open={()=>setPalette(true)} focus={focus} leaveFocus={()=>setFocus(false)}/>
    <main>
      <section id="overview" className="hero">
        <DotBackdrop/>
        <div className="hero-inner">
          <div className="hero-copy"><div className="hero-label"><svg width="23" height="13" viewBox="0 0 23 13" fill="none" aria-hidden="true"><path d="M0 7h4l3-5 4 10 4-9 3 4h5" stroke="currentColor" strokeWidth="1.5"/></svg>Spatial intelligence</div>
          <h1>From motion<br/>to <em>mathematics.</em></h1>
          <p>Track a pendulum on video, compare equations for its motion, and predict its next swing.</p>
          <div className="hero-actions"><a className="primary-action" href="#workspace">Launch laboratory <Icon name="arrow" size={17}/></a><a className="text-action" href="#method">Explore the method <span aria-hidden="true">↘</span></a></div>
          <Health/></div>
          <div className="instrument-wrap"><MotionPlate/></div>
        </div>
      </section>
      <section id="workspace" className="workspace section-wrap" aria-labelledby="lab-title">
      <div className="section-intro"><div><span className="kicker"><i/>Video analysis</span><h2 id="lab-title">Pendulum laboratory<span>.</span></h2></div>
      <button className="subtle focus-button" aria-pressed={focus} onClick={()=>{setFocus(!focus);navigate("workspace");}}><Icon name="focus" size={15}/>{focus?"Exit focus":"Focus mode"}</button></div>
      <div className="workgrid"><section className="field panel" aria-label="Observation field">
        <div className="panel-heading"><h2><Icon name="scope"/>Observation field</h2><span className="screen-status">{file ? "Video input" : "Setup schematic"}</span></div>
        <div className="viewfinder">
          {!src ? <SetupDiagram/> : <div className="video-frame" style={size ? {aspectRatio:`${size.width}/${size.height}`,width:`min(100%, calc(var(--field-height) * ${size.width/size.height}))`} : undefined}
            data-testid="pivot-surface" onClick={e=>{
              if (!size || locked) return;
              const box = e.currentTarget.getBoundingClientRect();
              const clamp = (n:number, max:number) => Math.min(max-1,Math.max(0,Math.floor(n*max)));
              choosePoint(clamp((e.clientX-box.left)/box.width,size.width),clamp((e.clientY-box.top)/box.height,size.height));
            }}>
            <video key={src} src={src} ref={video} preload="auto" muted playsInline onLoadedMetadata={e=>{
              const v=e.currentTarget;
              if (v.videoWidth < 2 || v.videoHeight < 2 || (Number.isFinite(v.duration) && v.duration > 30.001)) {
                setSize(null);setError("Select a recording up to 30 seconds long with a valid image size.");return;
              }
              setSize({width:v.videoWidth,height:v.videoHeight});setDuration(Number.isFinite(v.duration)?v.duration:0);
            }} onError={()=>{setSize(null);setError("This browser could not preview the video. Try H.264 MP4 or VP8 WebM.");}}/>
            {size && tracked?.theta_rad != null && tracked.x_px != null && tracked.y_px != null && <i className="bob-marker" aria-label="Tracked bob" style={{left:`${(tracked.x_px+.5)/size.width*100}%`,top:`${(tracked.y_px+.5)/size.height*100}%`}}/>}
            {pivot && size && <i className="crosshair" style={{left:`${(pivot.x+.5)/size.width*100}%`,top:`${(pivot.y+.5)/size.height*100}%`}}/>}
          </div>}
        </div>
        <div className="field-foot">{size ? <><span>{size.width} × {size.height} px</span><label>Inspect frame <input aria-label="Inspect recording time" type="range" min="0" max={duration} step=".01" value={time} disabled={!duration || locked} onChange={e=>{const t=Number(e.target.value);seek(t);}}/></label><span>{time.toFixed(2)} s</span></> : <><span>Reference geometry</span><span>θ from downward vertical</span></>}</div>
      </section>
      <section className="setup panel" aria-label="Experiment setup"><div className="panel-heading"><h2>Experiment setup</h2></div>
        <div className="controls"><h3><span className="step">1</span>Recording</h3>
          <input className="hidden" ref={picker} aria-label="Video recording" type="file" accept="video/*,.mp4,.webm,.mov,.avi,.mkv" disabled={locked} onChange={e=>{const pick=e.target.files?.[0];if(pick)accept(pick);e.target.value="";}}/>
          <button className={`drop ${dragging?"drag":""}`} disabled={locked} onClick={()=>picker.current?.click()}
            onDragOver={e=>{e.preventDefault();setDragging(true);}} onDragLeave={()=>setDragging(false)} onDrop={e=>{e.preventDefault();setDragging(false);if(!locked && e.dataTransfer.files[0])accept(e.dataTransfer.files[0]);}}>
            <Icon name="upload" size={22}/><span>{file ? file.name : "Choose a video"}<small>{file ? (example?"Synthetic example · replace recording":"Click to replace recording") : "Drop a file · up to 32 MiB / 30 s"}</small></span></button>
          <small className="file-note">{file ? (file.size / 1048576).toFixed(2)+" MiB" : "MP4 · MOV · WebM · MKV · AVI"}</small>
          <button className="sample-link" disabled={loading || locked} onClick={loadExample}>{loading?"Loading example…":"Load example"}<Icon name="arrow" size={14}/></button>
          <div className="pivot-control"><h3><span className="step">2</span>Fixed pivot</h3><p>{example?"Click the fixed support at the top of the string. The example pivot is (96, 19) px.":"Select the suspension point in the video or enter its pixel coordinates."}</p>
          <div className="coords">{["x","y"].map((axis,i)=><label key={axis}>{axis.toUpperCase()} <input aria-label={`Pivot ${axis} (px)`} type="number" step="1" min="0" max={size?(i?size.height:size.width)-1:undefined} placeholder="—" value={coords[i]} disabled={!size || locked} onChange={e=>updateCoordinate(i,e.target.value)}/>px</label>)}</div></div>
          <button className="run" disabled={!pivot || !size || locked || loading} onClick={run}><Icon name="wave"/>{locked ? "Analysis running" : "Run analysis"}<Icon name="arrow"/></button>
          {phase && <div className="job"><span role="status">{phase}</span><button onClick={()=>controller.current?.abort()}>Cancel</button></div>}
          {error && <div className="error" role="alert">{error}</div>}
        </div></section>
        <div className="inspector-slot"><ResultInspector data={result}/></div>
      </div>
      {result && file && <Results data={result} name={file.name} synthetic={example} time={time} onSeek={seek}/>}
      </section>
      <Method/>
    </main>
    <footer className="site-footer"><div className="footer-inner"><a href="#overview" className="brand" onClick={()=>setFocus(false)}><Mark/>PHYSIQ</a><span>Single-plane pendulum analysis</span><a href="#overview" onClick={()=>setFocus(false)}>Back to overview ↑</a></div></footer>
    {palette && <Palette commands={commands} close={()=>setPalette(false)}/>}
  </div>;
}
