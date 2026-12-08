const {test}=require("node:test");
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const ts=require("typescript");
const drain=()=>new Promise(resolve=>setImmediate(resolve));

// Execute the actual canvas lifecycle with a mock renderer, never a provider.
function chartHarness(fail=false) {
  const slots=[],effects=[],series=[],observers=[];
  let cursor=0,theme="dark",removed=0,options,crosshair;
  const app={},container={clientWidth:640,closest:()=>app};
  const react={
    useRef(value){return slots[cursor++]??={current:value};},
    useState(value){const i=cursor++;if(!(i in slots)) slots[i]=value;return [slots[i],v=>{slots[i]=v;}];},
    useEffect(effect,deps){const i=cursor++,old=slots[i];if(!old || deps.some((v,n)=>v!==old.deps[n])) effects.push(()=>{old?.cleanup?.();slots[i]={deps,cleanup:effect()};});},
  };
  const jsx=(type,props)=>{if(props?.ref) props.ref.current=container;return {type,props};};
  const add=kind=>configuration=>{
    const item={kind,options:configuration,data:[],scale:{},setData(data){this.data=data;},applyOptions(next){Object.assign(this.options,next);},
      priceScale(){return {applyOptions:next=>Object.assign(item.scale,next)};}};
    series.push(item);return item;
  };
  const api={addCandlestickSeries:add("candles"),addLineSeries:add("line"),addHistogramSeries:add("volume"),
    timeScale:()=>({fitContent(){}}),subscribeCrosshairMove(callback){crosshair=callback;},applyOptions(next){options=next;},remove(){removed++;}};
  class Observer {
    constructor(callback){this.callback=callback;observers.push(this);}
    observe(target){this.target=target;}
    disconnect(){this.disconnected=true;}
  }
  const palette={dark:{"--accent":"#937cff","--chart-ema":"#e2b66e","--positive":"#54bea4","--negative":"#d97a91"},
    light:{"--accent":"#6655b5","--chart-ema":"#94601c","--positive":"#147563","--negative":"#a83557"}};
  const getComputedStyle=()=>({getPropertyValue:key=>palette[theme][key] || "#888888"});
  const code=ts.transpileModule(fs.readFileSync(path.join(__dirname,"../components/cosmos/PaperMarketDesk.tsx"),"utf8"),
    {compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2021,jsx:ts.JsxEmit.ReactJSX}}).outputText;
  const loaded={exports:{}};
  new Function("exports","module","require","getComputedStyle","ResizeObserver","MutationObserver",code+"\nexports.Chart=HistoryChart;")(
    loaded.exports,loaded,id=>{
      if(id==="react") return react;
      if(id==="react/jsx-runtime") return {jsx,jsxs:jsx};
      if(id==="./StrategySettings") return {ResearchTimeframeSettings:()=>null};
        if(id==="./OrbitControls") return {InstrumentRing:()=>null};
        if(id==="./Art") return {Icon:()=>null};
      if(id==="lightweight-charts") return {ColorType:{Solid:"solid"},createChart(_host,initial){if(fail) throw Error("Canvas unavailable");options=initial;return api;}};
      assert.equal(id,"./paper-market-desk.css");return {};
    },getComputedStyle,Observer,Observer);
  function* walk(node){if(Array.isArray(node)){for(const n of node) yield* walk(n);}else if(node?.props){yield node;yield* walk(node.props.children);}}
  return {series,observers,render(props){cursor=0;const result=loaded.exports.Chart(props);while(effects.length) effects.shift()();return [...walk(result)];},
    dispose(){for(const slot of slots) slot?.cleanup?.();},setTheme(value){theme=value;observers.find(o=>o.target===app)?.callback();},
    hover(event){crosshair(event);},get options(){return options;},get removed(){return removed;}};
}
const rows=[{at:"2026-10-01T21:00:00Z",open:"100",high:"105",low:"99",close:"104",volume:"1000"},
  {at:"2026-10-02T21:00:00Z",open:"104",high:"105",low:"100",close:"102",volume:"0"}];
const overlays=[{id:"sma",period:20,status:"calculated",reason:"",points:[{at:rows[0].at,value:"101.12345678"}]},
  {id:"ema",period:50,status:"calculated",reason:"",points:[{at:rows[1].at,value:"100.76543210"}]}];

test("candles, volume and server averages share time, update for light mode and clean up",async()=>{
  const h=chartHarness(),props={rows,overlays,symbol:"AAPL",timeframe:"daily"};
  h.render(props);await drain();
  assert.deepEqual(h.series.map(s=>s.kind),["candles","volume","line","line"]);
  const [price,volume,sma,ema]=h.series;
  assert.deepEqual(volume.data.map(p=>p.value),[1000,0],"A real zero-volume bar stays zero");
  assert.equal(volume.data[0].color,"#54bea4");assert.equal(volume.data[1].color,"#d97a91");
  assert.equal(volume.options.priceScaleId,"volume");assert.equal(volume.options.priceFormat.type,"volume");
  assert.equal(volume.scale.scaleMargins.top,.82);assert.equal(h.options.rightPriceScale.scaleMargins.bottom,.26);
  assert.equal(sma.data[0].value,101.12345678);assert.equal(ema.data[0].time,volume.data[1].time);
  assert.equal(ema.options.lineStyle,2,"EMA also differs by dash style, not color alone");
  h.setTheme("light");
  assert.equal(price.options.upColor,"#147563");assert.equal(volume.data[1].color,"#a83557");
  assert.equal(sma.options.color,"#6655b5");assert.equal(ema.options.color,"#94601c");
  h.hover({time:volume.data[1].time,seriesData:new Map([[price,{close:102}],[volume,{value:0}],[ema,{value:100.7654321}]])});
  const rendered=h.render(props);
  assert.match(rendered.find(n=>n.props.className==="market-chart-caption").props.children,/Volume 0.*EMA 50/);
  assert.ok(rendered.some(n=>n.props.role==="img" && n.props["aria-label"].includes("bar table")));
  h.dispose();assert.equal(h.removed,1);assert.ok(h.observers.every(o=>o.disconnected));
});

test("close-only prices remain a line, warming averages stay unavailable and a failed canvas has recovery text",async()=>{
  const closeOnly=rows.map(({at,close,volume})=>({at,close,volume}));
  const props={rows:closeOnly,overlays:[{id:"ema",period:50,status:"unavailable",reason:"Needs 50 completed bars.",points:[]}],symbol:"AAPL",timeframe:"monthly"};
  const h=chartHarness();h.render(props);await drain();
  assert.deepEqual(h.series.map(s=>s.kind),["line","volume"]);
  assert.ok(h.render(props).some(n=>n.type==="small" && n.props.children.includes("Needs 50 completed bars.")));
  h.dispose();
  const failed=chartHarness(true);failed.render(props);await drain();
  assert.match(failed.render(props).find(n=>n.props.role==="status").props.children,/data table/);
  failed.dispose();
});

test("leaving before the renderer loads cancels chart creation",async()=>{
  const h=chartHarness();h.render({rows,symbol:"AAPL",timeframe:"daily"});h.dispose();await drain();
  assert.equal(h.series.length,0);assert.equal(h.observers.length,0);
});
