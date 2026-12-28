// Runs the checker next to the page, so the page never freezes.
import { loadPyodide } from "./py/pyodide.mjs";

const here = new URL("./", import.meta.url).href;

// Pyodide waits forever if its largest file doesn't load. So every failed download is noticed here.
const failure = new Promise((_, reject) => {
  const get = self.fetch;
  self.fetch = async (...what) => {
    try {
      const reply = await get(...what);
      if (!reply.ok) throw new Error(`${reply.url} didn't load: ${reply.status}`);
      return reply;
    } catch (error) {
      reject(error);
      throw error;
    }
  };
});

async function load() {
  if (typeof WebAssembly !== "object") throw new Error("This browser has no WebAssembly.");
  const [python, files] = await Promise.all([
    loadPyodide({ indexURL: here + "py/" }),
    fetch(here + "checker.zip").then((reply) => reply.arrayBuffer()),
  ]);
  python.unpackArchive(files, "zip");
  return python.pyimport("answer");
}

const ready = Promise.race([load(), failure]);

ready.then(() => postMessage({ ready: true }), (error) => postMessage({ failed: String(error) }));

onmessage = async ({ data }) => {
  const answer = await ready;
  try {
    const text = answer.check.callKwargs(new Uint8Array(data.email), { contacts: data.contacts, inside: data.inside });
    postMessage({ number: data.number, result: JSON.parse(text) });
  } catch (error) {
    postMessage({ number: data.number, failed: String(error) });
  }
};
