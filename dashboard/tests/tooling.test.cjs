const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const os = require("node:os");
const crypto = require("node:crypto");
const { ESLint } = require("eslint");
const { getRootDirs } = require("../vendor/next-lint/dist/utils/get-root-dirs.js");
const source = require("../vendor/next-lint/SOURCE.json");
const policy = require("./lint-policy.json");

// This snapshot is the reviewed 62-rule policy before dependency replacement.
// Change it only after reviewing the matching upstream Next configuration.
test("lint policy retains every active rule, severity and option", async () => {
  const config = await new ESLint().calculateConfigForFile("components/cosmos/Workspace.tsx");
  assert.deepEqual(Object.fromEntries(Object.entries(config.rules).filter(([, v]) => v[0] !== 0)), policy);
  assert.equal(Object.keys(policy).length, 62);
});

test("all upstream Next rule files retain their reviewed bytes", () => {
  const vendor = path.join(__dirname, "../vendor/next-lint");
  for (const [file, expected] of Object.entries(source.upstreamFileHashes)) {
    const actual = crypto.createHash("sha256").update(fs.readFileSync(path.join(vendor, file))).digest("hex");
    assert.equal(actual, source.modifications[file]?.adaptedSha256 ?? expected, file);
  }
  assert.equal(Object.keys(source.modifications).length, 1);
  assert.equal(Object.keys(source.upstreamFileHashes).filter(f => f.startsWith("dist/rules/") && f.endsWith(".js")).length, 22);
});

test("configured lint roots match directories and Windows paths, not files", () => {
  const temp = fs.mkdtempSync(path.join(os.tmpdir(), "gekko2-lint-roots-"));
  const previous = process.cwd();
  try {
    fs.mkdirSync(path.join(temp, "apps/one"), { recursive: true });
    fs.mkdirSync(path.join(temp, "apps/two with spaces"), { recursive: true });
    fs.writeFileSync(path.join(temp, "apps/not-a-directory"), "fixture");
    process.chdir(temp);
    const context = rootDir => ({ cwd: temp, settings: { next: { rootDir } } });
    const normalize = values => values.map(v => path.resolve(v)).sort();
    assert.deepEqual(getRootDirs(context(undefined)), [temp]);
    assert.deepEqual(normalize(getRootDirs(context("apps/*"))), [path.join(temp, "apps/one"), path.join(temp, "apps/two with spaces")].sort());
    assert.deepEqual(normalize(getRootDirs(context("apps\\one"))), [path.join(temp, "apps/one")]);
    assert.deepEqual(normalize(getRootDirs(context(["apps/one", 123, "apps/two with spaces"]))), [path.join(temp, "apps/one"), path.join(temp, "apps/two with spaces")].sort());
    assert.deepEqual(getRootDirs(context("apps/missing")), []);
    assert.throws(() => getRootDirs(context("apps/{one,two}")), /contain no braces/);
    assert.throws(() => getRootDirs(context("x".repeat(1025))), /at most 1024/);
  } finally {
    process.chdir(previous);
    fs.rmSync(temp, { recursive: true, force: true });
  }
});

test("lint still catches hooks, accessibility, Next navigation and script violations", async () => {
  const eslint = new ESLint();
  const examples = [
    ['import { useState } from "react"; export default function Example({enabled}) { if(enabled) useState(0); return <div/>; }', "react-hooks/rules-of-hooks", 2],
    ['export default function Example(){ return <button aria-fake="x">Test</button>; }', "jsx-a11y/aria-props", 1],
    ['export default function Example(){ return <a href="/">Home</a>; }', "@next/next/no-html-link-for-pages", 2],
    ['export default function Example(){ window.location.href="/settings"; return <div/>; }', "@next/next/no-location-assign-relative-destination", 1],
    ['export default function Example(){ return <script src="/fixture.js"/>; }', "@next/next/no-sync-scripts", 2],
  ];
  for (const [code, ruleId, severity] of examples) {
    const [result] = await eslint.lintText(code, { filePath: "app/page.tsx" });
    assert.ok(result.messages.some(message => message.ruleId === ruleId && message.severity === severity), `${ruleId}: ${JSON.stringify(result.messages)}`);
  }
  const [valid] = await eslint.lintText('export default function Example(){return <button aria-label="Home">Home</button>;}', { filePath: "app/page.tsx" });
  assert.equal(valid.messages.length, 0);
});
