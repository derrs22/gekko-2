const {test}=require("node:test");
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const ts=require("typescript");
const loaded={exports:{}};
const code=ts.transpileModule(fs.readFileSync(path.join(__dirname,"../components/cosmos/ResearchHistoryFit.ts"),"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2021}}).outputText;
new Function("exports","module",code)(loaded.exports,loaded);
const {requiredResearchBars,completedBarCount,researchHistoryFit}=loaded.exports;
const library={selected:["trend","breakout"],parameters:{trend:{slow:200},breakout:{lookback:20}}};
const history={symbol:"NVDA",count:330,timeframe:"daily",barCount:330,dailyCount:330,barCounts:{daily:330,weekly:65,monthly:14}};

test("lookbacks use saved parameters and price comparisons require the extra completed bar",()=>{
  assert.equal(requiredResearchBars("trend",{slow:200}),200);
  assert.equal(requiredResearchBars("trend",{slow:30}),30);
  assert.equal(requiredResearchBars("mean_reversion",{lookback:20}),20);
  assert.equal(requiredResearchBars("breakout",{lookback:20}),21);
  assert.equal(requiredResearchBars("rotation",{lookback:60}),61);
  assert.equal(requiredResearchBars("pairs",{lookback:120}),null);
  assert.equal(requiredResearchBars("trend"),null);
  assert.equal(requiredResearchBars("trend",{slow:NaN}),null);
});

test("counts are actual completed periods without estimating from raw daily rows",()=>{
  assert.equal(completedBarCount(history,"weekly"),65);
  assert.equal(completedBarCount(history,"monthly"),14);
  assert.equal(completedBarCount({symbol:"NVDA",count:400,timeframe:"daily",barCount:400},"weekly"),null);
  assert.equal(completedBarCount({symbol:"NVDA",count:400,timeframe:"weekly",barCount:37},"weekly"),37);
  assert.equal(completedBarCount({symbol:"NVDA",count:400,timeframe:"weekly",barCount:37},"daily"),400);
  assert.equal(completedBarCount(undefined,"daily"),null);
  assert.equal(completedBarCount({...history,barCounts:{monthly:0}},"monthly"),0);
});

test("mixed techniques remain researchable when one lookback fits and custom settings are honored",()=>{
  const before=JSON.stringify([library,history]);
  let fit=researchHistoryFit(library,[history],"weekly","NVDA")[0];
  assert.equal(fit.available,65);assert.equal(fit.blocked,false);
  assert.equal(fit.techniques[0].blocked,true);assert.match(fit.techniques[0].reason,/135 more/);
  assert.equal(fit.techniques[1].blocked,false);
  fit=researchHistoryFit(library,[history],"monthly","NVDA")[0];assert.equal(fit.blocked,true);
  assert.equal(researchHistoryFit({...library,selected:["trend"],parameters:{trend:{slow:12}}},[history],"monthly","NVDA")[0].blocked,false);
  assert.equal(JSON.stringify([library,history]),before,"Preflight never changes saved rules or data");
});

test("rotation requires two stocks and all saved histories while unknown data may still be fetched",()=>{
  const rotation={selected:["rotation"],parameters:{rotation:{lookback:60}}};
  let fit=researchHistoryFit(rotation,[history],"daily","NVDA")[0];assert.equal(fit.blocked,true);assert.match(fit.techniques[0].reason,/two saved stocks/);
  fit=researchHistoryFit(rotation,[history,{...history,symbol:"AAPL",barCounts:{daily:30}}],"daily","NVDA")[0];assert.equal(fit.blocked,true);assert.match(fit.techniques[0].reason,/Every saved stock/);
  assert.equal(researchHistoryFit(library,[],"daily","AAPL")[0].blocked,false);
  assert.equal(researchHistoryFit(library,[history],"monthly","AAPL")[0].available,null);
  assert.equal(researchHistoryFit({selected:["trend"]},[history],"monthly","NVDA")[0].blocked,false,"Missing saved parameters cannot become an invented default");
});
