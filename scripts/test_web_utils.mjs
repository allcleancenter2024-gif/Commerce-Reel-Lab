import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import ts from "typescript";
const source = await readFile(
  new URL("../apps/web/src/api.ts", import.meta.url),
  "utf8",
);
const output = ts.transpileModule(source, {
  compilerOptions: {
    target: ts.ScriptTarget.ES2022,
    module: ts.ModuleKind.ES2022,
  },
}).outputText;
const { money, explain, RequestError } = await import(
  "data:text/javascript;base64," + Buffer.from(output).toString("base64")
);
assert.equal(money(10, "KRW"), "₩10");
assert.equal(money(1, "USD"), "US$0.01");
assert.equal(money(9007199254740991, "USD"), "US$90,071,992,547,409.91");
assert.equal(money(-1, "USD"), "-US$0.01");
assert.match(
  explain(new RequestError("REVISION_CONFLICT", 409)),
  /프로젝트가 변경/,
);
assert.doesNotMatch(explain(new Error("secret database content")), /secret/);
console.log("Web utilities: 6 checks passed.");
