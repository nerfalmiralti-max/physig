import {useExperiment} from "../../components/experiment-session";
import {choices, groups} from "../../components/measurements";
import "./measurement-controls.css";

export default function MeasurementControls({disabled}:{disabled:boolean}) {
  const {measurements:draft, configure, settings}=useExperiment();
  const update=(name:string,value:string)=>configure({...draft,[name]:value});
  return <fieldset className="lab-measure" disabled={disabled}>
    <label>Tracking method
      <select value={settings.method} onChange={e=>update("method",e.target.value)}>
        <option value="learned">Standard · SVM</option>
        <option value="nut">nut-v1 · Experimental</option>
      </select>
    </label>
    {settings.method==="nut" && <p>For a hollow metallic bob. Trained on synthetic data. Accuracy on physical M14 nuts is unknown.</p>}
    <details>
      <summary><span>Advanced calibration</span><small>{settings.error?"Check":settings.header?"Set":"Optional"}</small></summary>
      <p>Leave unknowns blank. Bounds are absolute unless marked relative. References appear in the report. Omit personal data.</p>
      {groups.map(([title,fields,hint])=><fieldset key={title}>
        <legend>{title}</legend><p>{hint}</p>
        {fields.map(([name,label])=><label key={name}>{label}
          {choices[name] ?
            <select value={draft[name]??""} onChange={e=>update(name,e.target.value)}>
              <option value="">Unknown</option>
              {Object.entries(choices[name]).map(([value,text])=><option key={value} value={value}>{text}</option>)}
            </select> :
            <input type="text" autoComplete="off" spellCheck={false}
              inputMode={name.endsWith(".reference")||name==="vertical_rad"||name==="initial_angle_rad"?"text":"decimal"}
              value={draft[name]??""} onChange={e=>update(name,e.target.value)}/>}
        </label>)}
      </fieldset>)}
      <button type="button" onClick={()=>configure({method:settings.method})}>Clear measurements</button>
    </details>
    {settings.error && <p role="alert">{settings.error}</p>}
  </fieldset>;
}
