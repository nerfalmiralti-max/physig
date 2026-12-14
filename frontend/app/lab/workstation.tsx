"use client";
import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useExperiment } from "../../components/experiment-session";
import { Icon, SetupDiagram } from "../../components/instruments";
import Results, { ResultInspector } from "../../components/results";
import { nearest } from "../../components/scientific-lens";
import MeasurementControls from "./measurement-controls";
import "./workspace.css";

function Recovery({message}:{message:string}) {
  const {file,diagnostics}=useExperiment();
  const [feedback,setFeedback]=useState("");
  const details=diagnostics || JSON.stringify({app:"PHYSIQ",stage:"selection or preview",bytes:file?.size??null,
    mime:file?.type.match(/^video\/[a-z0-9.+-]+$/i)?.[0]??null});
  return <div className="error" role="alert">{message}
    <div className="recovery"><button onClick={async ()=>{
      try {await navigator.clipboard.writeText(details);setFeedback("Copied");}
      catch {setFeedback("manual");}
    }}>Copy diagnostics</button><Link href="/docs#troubleshooting">Help</Link></div>
    {feedback==="manual"?<textarea aria-label="Diagnostic details" readOnly onFocus={e=>e.target.select()} value={details}/>:feedback}
  </div>;
}

function RecordingControls() {
  const exp = useExperiment();
  const picker = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const {file, size, phase, error, coords, pivot, result, loading, synthetic} = exp;
  const locked = Boolean(phase);
  const detached = result && !file;
  const [elapsed,setElapsed]=useState(0);
  useEffect(()=>{
    if(!locked){setElapsed(0);return;}
    const start=Date.now(), timer=window.setInterval(()=>setElapsed(Math.floor((Date.now()-start)/1000)),1000);
    return ()=>clearInterval(timer);
  },[locked]);
  const hint = !file ? "Mark the suspension point in the first frame." :
    !size ? error?"Choose a playable video to continue.":"Waiting for the first video frame." :
    coords.some(v=>!v) ? "Select the suspension point in the frame or enter both coordinates." :
    !pivot ? `Use whole pixels. X ranges from 0 to ${size.width-1} and Y from 0 to ${size.height-1}.` :
    exp.settings.error ? "Check advanced calibration before analysis." :
    result ? "Changing the pivot or settings clears this analysis." :
    locked ? "Keep this page open while the video is analyzed." :
    `Pivot at (${pivot.x}, ${pivot.y}) px. Ready to analyze.`;

  function select(recording: File) {
    if (locked) return;
    if (detached) void exp.reconnect(recording);
    else exp.accept(recording);
  }
  return <section className="setup panel" aria-label="Experiment setup">
    <div className="panel-heading"><h2><Icon name="scan"/>Experiment setup</h2></div>
    <div className="controls">
      <div className={synthetic && file ? "source-stage example-loaded" : "source-stage"}>
      <h3><span className="step">1</span>{detached ? "Source video" : "Recording"}</h3>
      <input className="hidden" ref={picker} aria-label="Video recording" type="file"
        accept="video/*,.mp4,.webm,.mov,.avi,.mkv" disabled={locked}
        onChange={e=>{const pick=e.target.files?.[0];if(pick)select(pick);e.target.value="";}}/>
      <button className={dragging?"drop drag":"drop"} disabled={locked} onClick={()=>picker.current?.click()}
        onDragOver={e=>{e.preventDefault();setDragging(true);}} onDragLeave={()=>setDragging(false)}
        onDrop={e=>{e.preventDefault();setDragging(false);if(e.dataTransfer.files[0])select(e.dataTransfer.files[0]);}}>
        <Icon name="upload" size={22}/><span>{file?.name ?? (detached?"Attach original video":"Choose a video")}
          <small>{file ? (synthetic?"Synthetic example · replace":"Select to replace") : detached?"File verified by SHA-256":"Up to 32 MiB · 30 seconds"}</small></span>
      </button>
      <small className="file-note">{file ? [(file.size / 1048576).toFixed(2)+" MiB", exp.duration ? exp.duration.toFixed(2)+" s" : "",size ? size.width+" × "+size.height+" px":""].filter(Boolean).join(" · ") : detached?exp.sourceName:"Try H.264 MP4 or VP8 WebM"}</small>
      {!detached && <button className="sample-link" disabled={loading || locked} onClick={exp.loadExample}>{loading?"Loading example…":"Load example"}<Icon name="arrow" size={14}/></button>}
      {error && !size && <Recovery key={error} message={error}/>}
      </div>
      <div className="analysis-stage">
      <div className="pivot-control"><h3><span className="step">2</span>Fixed pivot</h3>
        {synthetic && !detached && <button className="sample-link preset" disabled={!size || locked || (pivot?.x===96 && pivot.y===19)}
          aria-label="Use example pivot" onClick={()=>exp.calibrate(["96","19"])}><Icon name="scope" size={15}/>Use example pivot · 96, 19</button>}
        <div className="coords">{["x","y"].map((axis,i)=><label key={axis}>{axis.toUpperCase()}
          <input aria-label={`Pivot ${axis} (px)`} type="number" inputMode="numeric" step="1" min="0" max={size?(i?size.height:size.width)-1:undefined}
            placeholder="—" value={coords[i]} disabled={!file || !size || locked}
            onChange={e=>exp.calibrate(coords.map((value,j)=>i===j?e.target.value:value))}/>px</label>)}</div>
        <p id="run-hint">{detached?"Reattach the source video to recalibrate or repeat analysis.":hint}</p>
      </div>
      {size && <MeasurementControls disabled={locked || loading || !file}/>}
      {file && size && !result && !phase && exp.duration>5 && size.height>=720 &&
        <p className="budget-note">Long or high-resolution clips can exceed the hosted time limit. For a first test, try a 5-second copy. Keep the original for offline analysis.</p>}
      {!detached && <button className="run" aria-describedby="run-hint" disabled={!pivot || !size || locked || loading || !!exp.settings.error} onClick={exp.run}><Icon name="wave"/>{locked?"Analysis running":"Run analysis"}<Icon name="arrow"/></button>}
      {phase && <div className="job"><span role="status">{phase}</span><span>{elapsed} s</span><button onClick={exp.cancel}>Cancel</button></div>}
      {phase && elapsed>15 && <p className="budget-note">The server may take a minute to start. Processing has a separate 120-second limit.</p>}
      {error && size && <Recovery key={error} message={error}/>}
      {result && <a className="phone-report" href="#results">View graph &amp; export report <Icon name="arrow" size={16}/></a>}
      {result?.report.forecast_model && <Link className="sample-link" href="/simulation?source=fit">Explore fitted model <Icon name="arrow" size={14}/></Link>}
      </div>
    </div>
  </section>;
}

function Viewport() {
  const {src,size,time,setTime,duration,setDuration,setSize,pivot,calibrate,phase,result,setError,file} = useExperiment();
  const video = useRef<HTMLVideoElement>(null);
  const [playing,setPlaying] = useState(false);
  const rows = result?.trajectory ?? [];
  const cursor = nearest(rows,time);
  const point = rows[cursor];
  // Charts use calibrated seconds. Media seeks must stay on the original decoder timeline.
  const mediaTime = point?.recorded_time_s ?? time;
  const physicalEnd = rows.at(-1)?.time_s ?? duration;
  const locked = Boolean(phase);
  const detached = result && !src;
  useEffect(()=>{
    if(!src || size)return;
    const timer=window.setTimeout(()=>{
      if(video.current && !video.current.error && video.current.readyState<2)
        setError("The preview did not load. Try a shorter H.264 MP4 clip or a different browser.");
    },20000);
    return ()=>window.clearTimeout(timer);
  },[src,size,setError]);
  useEffect(()=>{
    const v=video.current;
    if(v && !playing && v.readyState>0 && Math.abs(v.currentTime-mediaTime)>.0005)v.currentTime=mediaTime;
  },[mediaTime,playing,src]);
  useEffect(()=>{
    if (phase || result) { video.current?.pause();setPlaying(false); }
  },[phase,result]);

  function seek(t:number) {
    video.current?.pause();
    setPlaying(false);
    setTime(rows.length?rows[nearest(rows,t)].time_s:t);
  }
  function pick(e:React.MouseEvent<HTMLDivElement>) {
    if (!size || locked) return;
    const box=e.currentTarget.getBoundingClientRect();
    const clamp=(v:number,max:number)=>Math.min(max-1,Math.max(0,Math.floor(v*max)));
    const x=clamp((e.clientX-box.left)/box.width,size.width);
    const y=clamp((e.clientY-box.top)/box.height,size.height);
    if (pivot?.x!==x || pivot.y!==y) calibrate([String(x),String(y)]);
  }
  const path = size ? rows.slice(Math.max(0,cursor-18),cursor+1) : [];
  return <section className={"field panel"+(size && size.height>size.width?" portrait":"")} aria-label="Observation field">
    <div className="phone-pivot"><h3>{(size || result) && <span className="step">2</span>}
      {result?"Tracking view":size?pivot?"Check the pivot":"Mark the pivot":file?"Video preview":"Camera setup"}</h3>
      <Link href="/docs#pivot">Guide <Icon name="arrow" size={13}/></Link>
      {!file && !result && <p>Keep the camera still. Frame the pivot and the full swing from straight ahead.</p>}
      {size && !result && !locked && !pivot && <p>Tap the fixed point where the thread hangs. The bob moves below it.</p>}
    </div>
    <div className="panel-heading"><h2><Icon name="scope"/>Observation field</h2><span className="screen-status">{detached?"Local report":file?point?"Tracking overlay":"Video input":"Setup schematic"}</span></div>
    <div className="viewfinder">
      {detached ? <div className="no-source"><Icon name="file" size={32}/><strong>Source video unavailable</strong><p>Attach the original recording to see video playback. The saved trajectory and simulation are available below.</p></div> :
        !src ? <SetupDiagram/> :
          <div className="video-frame" style={size ? {aspectRatio:`${size.width}/${size.height}`,width:`min(100%, calc(var(--field-height) * ${size.width/size.height}))`} : undefined}
            data-testid="pivot-surface" onClick={pick}>
            <video key={src} src={src} ref={video} preload="auto" muted playsInline
              onPause={()=>setPlaying(false)} onPlay={()=>setPlaying(true)}
              onTimeUpdate={e=>{if(!e.currentTarget.paused)setTime(e.currentTarget.currentTime);}}
              onLoadedData={e=>{
                const v=e.currentTarget;
                if (v.videoWidth*v.videoHeight>4096*2304 || Math.max(v.videoWidth,v.videoHeight)>8192) {
                  setSize(null);setError("The image exceeds the decoder limit. Export a smaller copy and select the pivot again.");return;
                }
                if (v.videoWidth<2 || v.videoHeight<2 || (Number.isFinite(v.duration) && v.duration>30.001)) {
                  setSize(null);setError("Select a recording up to 30 seconds long with a valid image size.");return;
                }
                setSize({width:v.videoWidth,height:v.videoHeight});
                setDuration(Number.isFinite(v.duration)?v.duration:0);
                if(mediaTime>0)v.currentTime=mediaTime;
              }}
              onError={()=>{setSize(null);setError("This browser could not preview the video. Try H.264 MP4 or VP8 WebM.");}}/>
            {size && point && <svg className="observation-path" viewBox={`0 0 ${size.width} ${size.height}`} aria-hidden="true">
              {path.map((row,i)=>row.theta_rad!=null && row.x_px!=null && row.y_px!=null &&
                <circle key={row.time_s} cx={row.x_px+.5} cy={row.y_px+.5} r={size.width/310} fill="#d1bbff" opacity={(i+1)/path.length}/>)}
            </svg>}
            {size && point?.theta_rad!=null && point.x_px!=null && point.y_px!=null && <i className="bob-marker" aria-label="Tracked bob" style={{left:`${(point.x_px+.5)/size.width*100}%`,top:`${(point.y_px+.5)/size.height*100}%`}}/>}
            {pivot && size && <i className="crosshair" style={{left:`${(pivot.x+.5)/size.width*100}%`,top:`${(pivot.y+.5)/size.height*100}%`}}/>}
          </div>}
    </div>
    <div className="field-foot">{size && src ? <>
      {!result && <button title="Preview playback" aria-label={playing?"Pause recording":"Play recording"} onClick={()=>{const v=video.current;if(v)playing?v.pause():void v.play().catch(()=>setError("This recording cannot play in this browser."));}}><Icon name={playing?"pause":"play"} size={14}/></button>}
      <span>{size.width} × {size.height} px</span>
      <label>Inspect frame <input aria-label="Inspect recording time" type="range" min="0" max={physicalEnd} step=".001" value={time} disabled={!physicalEnd || locked} onChange={e=>seek(Number(e.target.value))}/></label>
      <span>{time.toFixed(3)} s</span></> : <><span>{detached?"Report only":"Reference geometry"}</span><span>θ from downward vertical</span></>}</div>
  </section>;
}

export default function Laboratory() {
  const exp=useExperiment();
  const [hidden,setHidden]=useState(false);
  const [inspector,setInspector]=useState(true);
  const state = exp.phase || (exp.result ? exp.result.report.scientific_decision.model_status.replaceAll("_"," ") :
    exp.error?exp.diagnostics?"Analysis interrupted":"Check recording":!exp.file?"No recording":!exp.size?"Reading video":exp.pivot?"Ready for analysis":"Select pivot");
  return <section className={["lab-workspace", hidden?"hide-setup":"", inspector?"":"hide-inspector",
    exp.result?"has-result":exp.error && !exp.size?"invalid-lab":exp.file?"has-video":"empty-lab"].join(" ")}>
    <div className="lab-heading"><h1>Pendulum laboratory</h1><span className="lab-status" role="status">{state}</span>
      <div className="lab-tools">
        <button className="subtle" aria-pressed={!hidden} onClick={()=>setHidden(!hidden)}><Icon name="panel" size={15}/>Setup</button>
        <button className="subtle" aria-pressed={inspector} onClick={()=>setInspector(!inspector)}><Icon name="scope" size={15}/>Inspector</button>
        {(exp.file || exp.result) && <button className="subtle" disabled={!!exp.phase} onClick={()=>{exp.newRecording();setHidden(false);}}><Icon name="reset" size={15}/>New experiment</button>}
      </div></div>
    <ol className="phone-steps" aria-label="Experiment progress">
      {["Video","Pivot","Analysis","Report"].map((label,index)=>{
        const active=exp.result?3:exp.pivot?2:exp.size?1:0;
        return <li key={label} aria-current={index===active?"step":undefined} className={index<active?"done":""}>
          <span>{index+1}</span>{label}</li>;
      })}
    </ol>
    <div className="workgrid">
      <RecordingControls/>
      <Viewport/>
      <div className="inspector-slot"><ResultInspector data={exp.result}/></div>
    </div>
    {exp.result && <Results data={exp.result} name={exp.name} synthetic={exp.synthetic} time={exp.time} onSeek={exp.setTime}/>}
  </section>;
}
