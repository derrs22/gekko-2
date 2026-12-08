"use client";

import type { CSSProperties, KeyboardEvent } from "react";
import { useState } from "react";
import { Icon, type IconName } from "./Art";

/** Connected choices stay ordinary buttons, including on touch and without WebGL. */
export function OrbitRail({label,items,value,onChange,className=""}:{
  label:string; items:{id:string;label:string;icon?:IconName;detail?:string;disabled?:boolean}[];
  value?:string; onChange:(id:string)=>void; className?:string;
}) {
  function move(event:KeyboardEvent<HTMLButtonElement>,id:string) {
    const available=items.filter(item=>!item.disabled);
    const index=available.findIndex(item=>item.id===id);
    const next=event.key==="Home"?0:event.key==="End"?available.length-1:
      event.key==="ArrowRight"?(index+1)%available.length:event.key==="ArrowLeft"?(index-1+available.length)%available.length:-1;
    if(next<0 || !available.length) return;
    event.preventDefault();
    // Focus explores a choice; selection remains an explicit Enter, Space or click.
    const buttons=Array.from(event.currentTarget.parentElement!.querySelectorAll<HTMLButtonElement>("button:not(:disabled)"));
    buttons[next]?.focus();
  }
  return <div className={`orbit-rail ${className}`} role="group" aria-label={label}>
    {items.map((item,index)=><button type="button" key={item.id} aria-pressed={value===undefined?undefined:value===item.id} disabled={item.disabled}
      onClick={()=>onChange(item.id)} onKeyDown={event=>move(event,item.id)}>
      <span className="rail-satellite" aria-hidden="true"><InstrumentRing/>{item.icon?<Icon name={item.icon} size={18}/>:<span className="rail-number">{String(index+1).padStart(2,"0")}</span>}</span>
      <span className="rail-copy">{item.label}{item.detail && <small>{item.detail}</small>}</span>
    </button>)}
  </div>;
}

// A single outline keeps the mechanical silhouette crisp at every instrument size.
const GEAR_OUTLINE=Array.from({length:48*4},(_,i)=>{
  const angle=(i/(48*4)*Math.PI*2)-Math.PI/2;
  const radius=i%4===1 || i%4===2?117:112;
  return `${i?"L":"M"}${(120+Math.cos(angle)*radius).toFixed(2)},${(120+Math.sin(angle)*radius).toFixed(2)}`;
}).join(" ")+" Z";
export function InstrumentRing({turn=0,className=""}:{turn?:number;className?:string}) {
  return <svg className={`instrument-ring ${className}`} style={{"--dial-turn":`${turn}deg`} as CSSProperties}
    viewBox="0 0 240 240" fill="none" aria-hidden="true">
    <path className="instrument-gear" d={GEAR_OUTLINE}/>
    <circle className="instrument-boundary" cx="120" cy="120" r="109"/>
    <circle className="instrument-ticks" cx="120" cy="120" r="105" pathLength="60" strokeDasharray=".12 .88"/>
    <circle className="instrument-inner" cx="120" cy="120" r="93"/>
    <g className="instrument-pointer"><path d="M120 9 L124 19 H116 Z"/><circle cx="120" cy="18" r="3"/>
      <path className="instrument-arc" d="M120 27 A93 93 0 0 1 200.54 166.5"/></g>
  </svg>;
}

const MARKETS=[
  {id:"stocks",label:"Stocks",icon:"strategies" as IconName,available:true,description:"US stocks are supported. Import a symbol’s daily history or fetch it through your configured Alpaca connection to chart and research it."},
  {id:"etfs",label:"ETFs",icon:"journal" as IconName,available:true,description:"US ETFs use the same paper workspace and saved timeframe. Add an ETF symbol’s history in My team; no market subscription is added here."},
  {id:"crypto",label:"Crypto",icon:"universe" as IconName,available:false,description:"Crypto research and trading are not connected in this release. Exploring this orbit does not change your account or switch the chart’s market."},
  {id:"fx",label:"FX",icon:"connections" as IconName,available:false,description:"Foreign exchange is not supported in this release. Your active market remains US stocks and ETFs."},
  {id:"futures",label:"Futures",icon:"shield" as IconName,available:false,description:"Futures and leveraged derivatives are not supported in this paper release. Your account limits stay unchanged."},
  {id:"options",label:"Options",icon:"sparkle" as IconName,available:false,description:"Options contracts are not supported in this release. No option orders or new market connections are created here."},
];
export function MarketOrbit() {
  const [selected,setSelected]=useState("stocks");
  const market=MARKETS.find(item=>item.id===selected)!;
  return <div className="market-orbit">
    <div className="market-orbit-heading"><span className="instrument-caption">Explore your markets</span><span>Supported now · US stocks &amp; ETFs</span></div>
    <OrbitRail className="market-satellites" label="Explore market availability" items={MARKETS.map(item=>({...item,detail:item.available?"Supported":"Not available"}))} value={selected} onChange={setSelected}/>
    <div className="market-orbit-reading" role="status"><strong>{market.label}<span>{market.available?"Supported":"Not available yet"}</span></strong><p>{market.description}</p></div>
  </div>;
}

const CONNECTION_STOPS=[
  {id:"paper-connection-title",label:"Workspace",detail:"Local bridge",icon:"connections" as IconName},
  {id:"paper-ai-connections-title",label:"Agent AI",detail:"Your models",icon:"agents" as IconName},
  {id:"research-tools-title",label:"Evidence",detail:"Your sources",icon:"strategies" as IconName},
  {id:"paper-setup-title",label:"Boundaries",detail:"Paper limits",icon:"shield" as IconName},
];
export function ConnectionOrbit({paired=false}:{paired?:boolean}={}) {
  return <section className="connection-orbit" aria-label="Explore connection settings">
    <div className="connection-orbit-core" aria-hidden="true"><InstrumentRing/><Icon name="connections" size={28}/></div>
    <div><p className="instrument-caption">Build your connections</p>
      <OrbitRail label="Connection sections" items={CONNECTION_STOPS.map(item=>({...item,disabled:item.id==="paper-setup-title" && !paired}))} onChange={id=>{
        const target=document.getElementById(id);
        target?.scrollIntoView({block:"start",behavior:"instant"});
        target?.focus({preventScroll:true});
      }}/></div>
  </section>;
}
