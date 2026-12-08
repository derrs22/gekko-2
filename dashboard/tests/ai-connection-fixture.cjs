// Load the shipped readiness function; component harnesses keep other UI boundaries mocked.
const fs=require("node:fs"),path=require("node:path"),ts=require("typescript");
const source=fs.readFileSync(path.join(__dirname,"../components/cosmos/PaperConnection.tsx"),"utf8");
const code=ts.transpileModule(source.split("\n").find(line=>line.startsWith("export function aiConnectionReady")),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2021}}).outputText;
const loaded={exports:{}};
new Function("exports",code)(loaded.exports);
module.exports=loaded.exports.aiConnectionReady;
