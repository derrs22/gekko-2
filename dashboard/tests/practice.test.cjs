const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const ts = require("typescript");
const code = ts.transpileModule(fs.readFileSync(path.join(__dirname,"../components/cosmos/practice.ts"),"utf8"),
  {compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
const moduleObject = {exports:{}};
new Function("exports","module",code)(moduleObject.exports,moduleObject);
const {practicePlan} = moduleObject.exports;

test("fictional $500 lesson distinguishes risk, notional, fees and cash",()=>{
  const result = practicePlan(500,1,"qualifies");
  assert.equal(result.quantity,4);
  assert.equal(result.riskBudget,5);
  assert.equal(result.plannedLoss,4.2);
  assert.equal(result.notional,200);
  assert.equal(result.fee,0.20);
  assert.equal(result.cashAfter,299.80);
});
test("no signal and missing averages cannot size a teaching entry",()=>{
  for(const state of ["no_signal","missing"]) {
    const result=practicePlan(500,1,state);
    assert.equal(result.qualifies,false);
    assert.equal(result.quantity,0);
    assert.equal(result.fee,0);
    assert.equal(result.cashAfter,500);
  }
});
test("lesson sizing stays within fictional cash and planned-risk budgets",()=>{
  for(const budget of [10,20,99.99,500,10000,1000000]) for(const risk of [0.1,1,5]) {
    const result=practicePlan(budget,risk,"qualifies");
    assert.ok(result.cashAfter>=0);
    assert.ok(result.plannedLoss<=result.riskBudget);
    assert.ok(Math.abs(result.notional+result.fee+result.cashAfter-budget)<0.011);
  }
});
test("invalid teaching inputs are rejected rather than producing a misleading size",()=>{
  for(const value of [NaN,Infinity,-100,0,9,1000001]) assert.throws(()=>practicePlan(value,1,"qualifies"),RangeError);
  for(const value of [NaN,Infinity,-1,0,6]) assert.throws(()=>practicePlan(500,value,"qualifies"),RangeError);
  assert.throws(()=>practicePlan(500,1,"unknown"),RangeError);
});
