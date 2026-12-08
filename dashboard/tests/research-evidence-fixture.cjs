const fs=require("node:fs");
const path=require("node:path");
const ts=require("typescript");
const assert=require("node:assert/strict");
const source=fs.readFileSync(path.join(__dirname,"../components/cosmos/ResearchEvidence.tsx"),"utf8");
const compiled=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2021,jsx:ts.JsxEmit.ReactJSX}}).outputText;
const loaded={exports:{}};
const jsx=(type,props)=>({type,props});
new Function("exports","module","require",compiled)(loaded.exports,loaded,id=>{
  assert.equal(id,"react/jsx-runtime");return {jsx,jsxs:jsx};
});
module.exports=loaded.exports;
