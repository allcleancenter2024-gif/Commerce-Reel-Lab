import { compileFromFile } from "json-schema-to-typescript";
import { mkdir, readFile, readdir, writeFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import path from "node:path";

const root = fileURLToPath(new URL("../", import.meta.url));
const names = (await readdir(path.join(root, "schemas"))).filter(name => name.endsWith(".json")).map(name => name.slice(0, -5)).sort();
const check = process.argv.includes("--check");
for (const name of names) {
  const source = path.join(root, "schemas", name + ".json");
  const destination = path.join(root, "generated", name + ".ts");
  const content = await compileFromFile(source, {
    bannerComment: "/* Generated from JSON Schema. Do not edit manually. */",
    style: { singleQuote: false, tabWidth: 2 },
  });
  if (check) {
    if (await readFile(destination, "utf8") !== content) {
      throw new Error("Contract drift: " + name);
    }
  } else {
    await mkdir(path.dirname(destination), { recursive: true });
    await writeFile(destination, content, "utf8");
  }
}
console.log(check ? "TypeScript contracts match." : "TypeScript contracts generated.");
