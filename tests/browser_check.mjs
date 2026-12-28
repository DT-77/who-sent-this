// Runs every made-up email through the checker as the browser does, and compares it with normal Python.
//   python build_page.py && node tests/browser_check.mjs
import { readFileSync, readdirSync } from "node:fs";
import { loadPyodide } from "../_site/py/pyodide.mjs";

const root = new URL("../", import.meta.url);
const read = (name) => new Uint8Array(readFileSync(new URL(name, root)));
const words = (name) => new TextDecoder().decode(read(name));
const python = await loadPyodide();
python.unpackArchive(read("_site/checker.zip"), "zip");
const answer = python.pyimport("answer");
const check = (name, contacts) => JSON.parse(answer.check.callKwargs(read(name), { contacts }));

let wrong = 0, count = 0, slowest = 0;
const compare = (name, contacts, expected) => {
  const start = performance.now();
  const got = check(name, contacts).answer;
  slowest = Math.max(slowest, performance.now() - start);
  count++;
  if (got !== expected) { wrong++; console.log(`${name}: ${got} instead of ${expected}`); }
};

const list = words("samples/list.csv").trim().split("\n").slice(1).map((line) => line.split(","));
for (const [file, , expected] of list) compare(`samples/${file}`, "northbank.example", expected);
const people = words("page/emails/contacts.txt");
for (const item of JSON.parse(words("_site/game.json"))) compare(`page/emails/${item.file}.eml`, people, item.answer.answer);
if (readdirSync(new URL("samples", root)).filter((f) => f.endsWith(".eml")).length !== list.length) wrong++;

console.log(`${count - wrong} of ${count} answers are the same as in normal Python. The slowest took ${Math.round(slowest)} ms.`);
process.exit(wrong ? 1 : 0);
