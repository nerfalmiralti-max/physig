"use client";

import { useEffect, useState } from "react";
import { Icon } from "../../components/instruments";
import s from "./guide.module.css";

const topics = [
  ["getting-started", "Getting started"],
  ["recording", "Recording a trial"],
  ["camera", "Camera positioning"],
  ["video", "Video requirements"],
  ["pivot", "Selecting the pivot"],
  ["models", "Physical models"],
  ["results", "Reading the report"],
  ["uncertainty", "Uncertainty"],
  ["ambiguity", "Ambiguous decisions"],
  ["troubleshooting", "Troubleshooting"],
  ["offline", "Offline setup"],
  ["privacy", "Privacy & files"],
  ["limitations", "Known limitations"],
];

export default function Contents() {
  const [open, setOpen] = useState(false);
  const [active, select] = useState(0);
  useEffect(() => {
    const sections = topics.map(([id]) => document.getElementById(id));
    function track() {
      const atEnd = window.scrollY + window.innerHeight >= document.documentElement.scrollHeight - 2;
      const next = sections.findIndex(section => section && section.getBoundingClientRect().top > 162);
      select(atEnd || next < 0 ? sections.length - 1 : Math.max(0, next - 1));
    }
    track();
    window.addEventListener("scroll", track, { passive: true });
    window.addEventListener("resize", track);
    return () => {
      window.removeEventListener("scroll", track);
      window.removeEventListener("resize", track);
    };
  }, []);

  return <nav aria-label="Table of contents" className={s.contents} data-open={open}
    onKeyDown={event => { if (event.key === "Escape") setOpen(false); }}>
    <strong>On this page</strong>
    <button aria-controls="guide-links" aria-expanded={open} onClick={() => setOpen(!open)}>
      <Icon name="book" size={17}/> Contents <span>{topics[active][1]}</span>
      <svg aria-hidden="true" viewBox="0 0 16 16" width="16" height="16" fill="none" stroke="currentColor">
        <path d={open ? "m3 10 5-5 5 5" : "m3 6 5 5 5-5"}/>
      </svg>
    </button>
    <div id="guide-links">
      {topics.map(([id, label], i) =>
        <a key={id} href={"#" + id} aria-current={active === i ? "location" : undefined}
          onClick={() => setOpen(false)}>{label}</a>)}
    </div>
  </nav>;
}
