// X-Physiq-Calibration. Use empty strings for omitted fields, including all bounds.
export type Method = "learned" | "nut";
export type Draft = Record<string, string>;
export type Measurements = Record<string, number | string | Record<string, number | string>>;
export type Submission = {method: Method; header?: string; error?: string};

export const groups = [
  ["Length & scale", [
    ["length_m","Measured length (m)"], ["length_bound_m","Length bound (m)"],
    ["reference_distance_m","Reference distance (m)"], ["reference_distance_px","Reference span (px)"],
    ["reference_distance_bound_m","Distance bound (m)"], ["reference_distance_bound_px","Span bound (px)"],
    ["meters_per_pixel","Direct scale (m/px)"], ["meters_per_pixel_bound","Scale bound (m/px)"],
  ], "Measure from the pivot to the center of mass. For scale, use a distance and its pixel span in the swing plane, or a direct scale."],
  ["Image & release", [
    ["geometry","Geometry"], ["pivot_bound_px","Pivot bound (px)"], ["position_bound_px","Bob position bound (px)"],
    ["vertical_rad","Vertical offset (°)"], ["vertical_bound_rad","Vertical bound (°)"],
    ["initial_angle_rad","Initial angle (°)"], ["initial_angle_bound_rad","Angle bound (°)"], ["release_method","Release method"],
  ], "Positive angles point right from image down. The release angle is recorded separately from the fit."],
  ["Independent timing", [
    ["clock.recorded_duration_s","Video interval (s)"], ["clock.reference_duration_s","Reference interval (s)"],
    ["clock.reference","Clock reference"], ["clock.relative_bound","Relative clock bound"],
  ], "Time the same events with a separate clock. Give relative error as a fraction below 1."],
  ["Gravity comparison", [
    ["gravity_reference.value_m_s2","Reference g (m/s²)"], ["gravity_reference.bound_m_s2","Gravity bound (m/s²)"],
    ["gravity_reference.reference","Gravity source"],
  ], "For independent comparison only. Never derive this value from the clip."],
] as const;

export const choices: Record<string,Record<string,string>> = {
  geometry: {unverified:"Unverified",frontoparallel_assumed:"Front view assumed",violated:"Non-planar or oblique"},
  release_method: {manual:"Manual",automatic:"Automatic",other:"Other"},
};

export function readDraft(input: {method:string; measurements?:Measurements}): Draft {
  const draft: Draft = {method:input.method};
  for (const [name,value] of Object.entries(input.measurements??{})) {
    if (typeof value==="object") {
      for (const [k,v] of Object.entries(value)) draft[name+"."+k]=String(v);
    } else draft[name]=String(name.endsWith("_rad") ? Number(value)*180/Math.PI : value);
  }
  return draft;
}

function parse(draft:Draft): string | undefined {
  const values:Measurements={};
  const numbers:Record<string,number>={};
  for (const [,fields] of groups) for (const [key,label] of fields) {
    const raw=draft[key]?.trim();
    if (!raw) continue;
    const [prefix,child]=key.split(".");
    let value: number|string=raw;
    if (choices[key]) {
      if (!Object.hasOwn(choices[key],raw)) throw Error("Choose a listed "+label.toLowerCase()+".");
    } else if (child==="reference") {
      if (Array.from(raw).length>96 || /[\p{C}\p{Z}]/u.test(raw.replaceAll(" ","")))
        throw Error(label+" needs up to 96 printable characters.");
    } else {
      const input=raw.replace(",",".");
      const number=Number(input);
      const angle=key.endsWith("_rad");
      const bound=key.includes("bound");
      const min=bound?0:angle?-180:1e-9;
      const max=angle?180:["pivot_bound_px","position_bound_px"].includes(key)?8192:1e6;
      if (!/^[+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?$/i.test(input) ||
          !Number.isFinite(number) || number<min || number>max)
        throw Error(label+" must be a number from "+min+" to "+max+".");
      value=angle?number*Math.PI/180:number;
      numbers[key]=value;
    }
    if (child) {
      const group=(values[prefix]??={}) as Record<string,number|string>;
      group[child]=value;
    } else values[key]=value;
  }
  const has=(key:string)=>numbers[key]!==undefined;
  const pairs=[
    ["length_m","length_bound_m","Length"],["meters_per_pixel","meters_per_pixel_bound","Scale"],
    ["reference_distance_m","reference_distance_bound_m","Reference distance"],
    ["reference_distance_px","reference_distance_bound_px","Reference span"],
    ["gravity_reference.value_m_s2","gravity_reference.bound_m_s2","Reference gravity"],
    ["initial_angle_rad","initial_angle_bound_rad","Initial angle"],["vertical_rad","vertical_bound_rad","Vertical offset"],
  ];
  for (const [key,bound,label] of pairs) {
    if (has(bound)&&!has(key)) throw Error(label+" is needed for its bound.");
    if (has(bound)&&!key.endsWith("_rad")&&numbers[bound]>=numbers[key])
      throw Error(label+" must exceed its bound.");
  }
  if (has("reference_distance_m")!==has("reference_distance_px")) throw Error("Enter both reference distance and pixel span.");
  if (has("meters_per_pixel")&&has("reference_distance_m")) throw Error("Use only one scale reference.");
  if (has("length_m")) values.length_source="measured";
  if (values.clock) {
    const clock=values.clock as Record<string,string|number>;
    if (!clock.reference||!clock.recorded_duration_s||!clock.reference_duration_s)
      throw Error("Timing needs both intervals and a clock reference.");
    const ratio=numbers["clock.reference_duration_s"]/numbers["clock.recorded_duration_s"];
    if (ratio<1/64||ratio>2||numbers["clock.relative_bound"]>=1)
      throw Error("Use a timing ratio between 1/64 and 2 and a relative bound below 1.");
    clock.source="independent";
  }
  if (values.gravity_reference&&(!has("gravity_reference.value_m_s2")||!draft["gravity_reference.reference"]?.trim()))
    throw Error("Reference gravity needs a value and its source.");
  if (!Object.keys(values).length) return;
  const header=JSON.stringify(values).replace(/[^\x20-\x7e]/g,c=>"\\u"+c.charCodeAt(0).toString(16).padStart(4,"0"));
  if (header.length>4096) throw Error("Shorten measurement references to fit the header.");
  return header;
}

export function submission(draft:Draft): Submission {
  const method = draft.method==="nut"?"nut":"learned";
  try {return {method,header:parse(draft)};}
  catch(e){return {method,error:e instanceof Error?e.message:"Check the measurement values."};}
}
