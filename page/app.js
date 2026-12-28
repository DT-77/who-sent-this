// The page. Everything from an email is shown as text only: this file never writes HTML.

const $ = (id) => document.getElementById(id);
const LABELS = { strong: "Strong", weak: "Weak", good: "Good" };
const MAX_FILE = 25 * 1024 * 1024;
const EXAMPLES = ["07-invoice", "09-locked", "05-scan", "03-login"];
const calm = matchMedia("(prefers-reduced-motion: reduce)");

function make(tag, options = {}, ...children) {
  const { on, ...rest } = options;
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(rest)) {
    if (value === undefined || value === false) continue;
    if (name === "class") node.className = value;
    else node.setAttribute(name, value === true ? "" : value);
  }
  if (on) node.addEventListener("click", on);
  node.append(...children.flat().filter((child) => child !== null && child !== undefined && child !== false));
  return node;
}

// Scrolls only if a part of it can't be seen.
function bring(node) {
  const { top, bottom, height } = node.getBoundingClientRect();
  if (top >= 0 && bottom <= innerHeight) return;
  node.scrollIntoView({ block: top < 0 || height > innerHeight ? "start" : "end", behavior: calm.matches ? "auto" : "smooth" });
}

/* ---- the checker, in a worker ---- */

let worker = null, waiting = null, count = 0, isReady = false;

function start() {
  if (worker) return;
  // A worker made like this must follow the rules of this page. So it can't send anything away either.
  const code = new Blob([`import ${JSON.stringify(new URL("worker.js", location.href).href)};`], { type: "text/javascript" });
  const address = URL.createObjectURL(code);
  try {
    worker = new Worker(address, { type: "module" });
  } catch (error) {
    return broken(error);
  }
  worker.onerror = (event) => broken(event.message);
  worker.onmessage = ({ data }) => {
    if (data.ready) {
      isReady = true;
      URL.revokeObjectURL(address);
      if (waiting) say("Checking ...");
    } else if (data.number === undefined) {
      broken(data.failed);
    } else if (waiting && data.number === waiting.number) {
      const { done } = waiting;
      free();
      done(data.failed ? { problem: "The checker stopped at this email. That is a mistake in the checker, so don't trust the email because of it." } : data.result);
      if (data.failed) console.error(data.failed);
    }
  };
}

function broken(error) {
  console.error("The checker didn't start:", error);
  stop();
  say("The checker can't start. Look at your internet connection and reload the page, or try a new version of Chrome, Edge, Firefox or Safari.");
}

function stop() {
  worker?.terminate();
  worker = null;
  isReady = false;
  free();
}

function free() {
  if (waiting) clearTimeout(waiting.timer);
  waiting = null;
  $("ask").querySelector(".main").disabled = false;
}

function check(email, inside = false) {
  if (waiting) return;
  back();
  start();
  if (!worker) return;
  waiting = { number: ++count, done: (result) => finished(result, email) };
  waiting.timer = setTimeout(() => {
    $("status").append(" This one takes long. ", make("button", { class: "link", type: "button", on: () => { stop(); say("Stopped."); } }, "Stop"));
  }, 15000);
  $("ask").querySelector(".main").disabled = true;
  say(isReady ? "Checking ..." : "Getting the checker ready. The first time, it loads 14 MB ...");
  worker.postMessage({ number: waiting.number, email, contacts: $("contacts").value, inside });
}

function say(text) { $("status").textContent = text; }

function finished(result, email) {
  if (result.problem) {
    say("");
    const noLines = result.problem.startsWith("There are no email headers");
    $("status").append(noLines ? "The hidden lines are missing. " : result.problem + " ",
      noLines ? "Copy the whole original email, not only the text that you see. \"Where are the hidden lines?\" below shows how." : "");
    if (noLines) $("ask").querySelector("details").open = true;
    return;
  }
  say("");
  show(result, () => check(email, true));
}

/* ---- the answer ---- */

function show(result, checkInside) {
  $("ask").hidden = $("examples").hidden = true;
  $("answer").hidden = $("lines").hidden = false;

  const serious = result.findings.filter((f) => f.strength !== "note");
  const notes = result.findings.filter((f) => f.strength === "note");
  const title = make("h2", { tabindex: "-1" }, result.headline);
  $("answer").replaceChildren(
    make("div", { class: `verdict ${result.answer}` }, title,
      make("p", {}, make("b", {}, result.sure + ". "), result.sure_why),
      make("dl", { class: "who" },
        make("dt", {}, "Name"), make("dd", {}, result.name || "(none)"),
        make("dt", {}, "Address"), make("dd", {}, result.from || "(none)"),
        make("dt", {}, "Subject"), make("dd", {}, result.subject || "(none)"))),
    make("h3", {}, "What to do"),
    make("ul", {}, result.what_to_do.map((step) => make("li", {}, step))),
    serious.length ? make("h3", {}, "Why") : "",
    ...serious.map((finding) => reason(finding, result)),
    notes.length ? make("details", {}, make("summary", {}, notes.length === 1 ? "One more note" : `${notes.length} more notes`),
      make("ul", {}, notes.map((n) => make("li", {}, make("b", {}, n.title + ". "), n.text)))) : "",
    make("h3", {}, "Keep in mind"),
    make("ul", {}, result.keep_in_mind.map((limit) => make("li", {}, limit))),
    make("div", { class: "row" },
      make("button", { class: "main", type: "button", on: again }, "Check another email"),
      result.inside && checkInside ? make("button", { type: "button", on: checkInside }, "Check the email inside") : null));

  $("which").textContent = result.which_lines;
  $("marked").replaceChildren(...parts(result));
  $("lines").classList.remove("opened");
  void $("lines").offsetWidth; // starts the drawing again
  $("lines").classList.add("opened");
  title.focus({ preventScroll: true });
  scrollTo({ top: 0, behavior: "instant" });
}

function reason(finding, result) {
  const place = result.findings.indexOf(finding);
  const line = result.lines.findIndex((l) => l.findings.includes(place));
  return make("article", { class: `finding ${finding.strength}` },
    make("h4", {}, make("em", {}, LABELS[finding.strength]), " ", finding.title),
    make("p", {}, finding.text),
    finding.maybe ? make("p", { class: "quiet" }, make("b", {}, "Could be honest: "), finding.maybe) : null,
    line >= 0 ? make("button", { class: "link", type: "button", on: () => point(line) }, "Show the line")
      : finding.proof.length ? make("details", {}, make("summary", {}, "Show what it found"), finding.proof.map((p) => make("pre", {}, p))) : null);
}

function parts(result) {
  const out = [];
  result.lines.forEach((line, number) => {
    let part = out.at(-1);
    if (!part || part.yours !== line.yours) {
      part = { yours: line.yours, list: make("ol") };
      out.push(part);
    }
    part.list.append(make("li", { id: `line-${number}`, class: line.findings.length ? "marked" : undefined, tabindex: "-1" },
      make("b", {}, line.name + ": "), line.value));
  });
  return out.map(({ yours, list }) => make("div", { class: yours ? "part yours" : "part" },
    make("p", {}, yours ? "Your mail service wrote these. You can believe them."
      : "These were already there when the email arrived. The sender could have made up every one, and the text too."), list));
}

function point(number) {
  document.querySelector(".here")?.classList.remove("here");
  const line = $(`line-${number}`);
  line.classList.add("here");
  line.focus({ preventScroll: true });
  line.scrollIntoView({ block: "center", behavior: calm.matches ? "auto" : "smooth" });
}

// The old answer goes away first. So it can never stand there for another email.
function back() {
  $("answer").hidden = $("lines").hidden = true;
  $("answer").replaceChildren();
  $("ask").hidden = $("examples").hidden = false;
}

function again() {
  back();
  $("raw").value = "";
  $("file").value = "";
  say("");
  $("raw").focus();
}

/* ---- what the reader gives ---- */

$("ask").addEventListener("submit", (event) => {
  event.preventDefault();
  const text = $("raw").value;
  if (!text.trim()) return say("Paste an email first, or open one of the examples.");
  check(new TextEncoder().encode(text));
});

async function open(file) {
  if (!file) return;
  if (file.size > MAX_FILE) return say("This file is larger than 25 MB. The checker doesn't read files of that size.");
  check(new Uint8Array(await file.arrayBuffer()));
}

$("file").addEventListener("change", () => open($("file").files[0]));
for (const kind of ["dragenter", "dragover"]) $("drop").addEventListener(kind, (event) => { event.preventDefault(); $("drop").classList.add("over"); });
for (const kind of ["dragleave", "drop"]) $("drop").addEventListener(kind, () => $("drop").classList.remove("over"));
for (const kind of ["dragover", "drop"]) addEventListener(kind, (event) => event.preventDefault()); // or the browser opens the file
$("drop").addEventListener("drop", (event) => {
  const file = event.dataTransfer.files[0];
  if (file) open(file);
  else if (event.dataTransfer.getData("text")) $("raw").value = event.dataTransfer.getData("text");
});
$("raw").addEventListener("focus", start, { once: true });

/* ---- the game ---- */

let emails = [], place = 0, right = 0, missed = [];

function round() {
  const item = emails[place];
  const { name, address, subject, text, pictures } = item.seen;
  const top = make("div", { class: "top" }, make("h3", { tabindex: "-1" }, subject), make("p", {}, make("b", {}, name)));
  const told = make("div", { "aria-live": "polite" });
  const once = (button, action) => { button.addEventListener("click", () => { action(); button.remove(); }); return button; };
  const raw = make("div", { class: "raw" });
  const showAddress = once(make("button", { type: "button" }, "Show the address"), () => top.append(make("p", { class: "address" }, address)));
  const clues = make("div", { class: "clues row" }, showAddress,
    once(make("button", { type: "button" }, "Show the hidden lines"), () => raw.append(make("pre", { tabindex: "0", "aria-label": "The hidden lines" }, item.raw.split(/\n\n/)[0]))));
  const choice = make("div", { class: "choice" },
    make("p", {}, "Is this really from ", make("b", {}, name), "?"),
    make("button", { type: "button", on: () => tell("fake") }, "No, it's fake"),
    make("button", { type: "button", on: () => tell("real") }, "Yes, it's real"));

  function tell(guess) {
    choice.remove();
    if (showAddress.isConnected) showAddress.click();
    const nobody = item.truth === "nobody", good = guess === item.truth;
    if (good) right++;
    else if (!nobody) missed.push(item);
    const title = make("h2", { tabindex: "-1" }, nobody ? "Nobody can tell from this email" : `${good ? "Right" : "Not quite"}. It's ${item.truth}.`);
    const last = place === emails.length - 1;
    told.append(make("div", { class: "told" }, title,
      make("p", {}, make("b", {}, item.look + " "), item.why),
      make("p", {}, "The checker says: ", make("b", {}, `"${item.answer.headline}"`)),
      make("div", { class: "row" },
        make("button", { class: "main", type: "button", on: () => { place++; last ? end() : round(); } }, last ? "See how you did" : "Next email"),
        make("button", { type: "button", on: () => example(item) }, "See its whole answer"))));
    title.focus({ preventScroll: true });
    bring(told);
  }

  $("round").replaceChildren(
    make("p", { class: "count" }, make("span", {}, `Email ${place + 1} of ${emails.length}`), make("span", {}, place ? `${right} right so far` : "")),
    make("article", { class: "mail" }, top,
      make("div", { class: "body" }, text, pictures.map((picture) => make("img", { src: "data:image/png;base64," + picture, alt: "A QR code" }))),
      raw, clues),
    choice, told);
  if (place) {
    top.querySelector("h3").focus({ preventScroll: true });
    if ($("round").getBoundingClientRect().top < 0) bring($("round"));
  }
}

function end() {
  const all = emails.filter((item) => item.truth !== "nobody").length;
  const title = make("h2", { tabindex: "-1" }, `${right} of ${all} right`);
  $("round").replaceChildren(make("div", { class: "told" }, title,
    missed.length ? make("p", {}, "You missed these:") : make("p", {}, "You found them all. Now try it on a Monday morning with 80 new emails."),
    missed.length ? make("ul", { class: "missed" }, missed.map((item) => make("li", {}, make("b", {}, `${item.seen.subject}. `), item.look))) : null,
    make("h3", {}, "Three things that help"),
    make("ul", {},
      make("li", {}, "Read the address, not the name. Begin at its end: northbank.example.keep-account.test belongs to keep-account.test."),
      make("li", {}, "New bank account, gift cards or a password? Call a number that you already have."),
      make("li", {}, "Not sure? Look at the hidden lines, or let the checker do it.")),
    make("div", { class: "row" },
      make("button", { class: "main", type: "button", on: () => { place = right = 0; missed = []; round(); } }, "Play again"),
      make("button", { type: "button", on: () => { location.hash = "check"; } }, "Check an email of your own"))));
  title.focus({ preventScroll: true });
  bring($("round"));
}

function example(item) {
  location.hash = "check";
  show(item.answer);
}

/* ---- which half of the page is open ---- */

function turn(first) {
  const game = location.hash === "#game";
  $("game-view").hidden = !game;
  $("check-view").hidden = game;
  document.querySelectorAll("nav a").forEach((link) => link.toggleAttribute("aria-current", (link.hash === "#game") === game));
  document.querySelector("nav [aria-current]").setAttribute("aria-current", "page");
  if (!first && $("answer").hidden) $(game ? "game-title" : "check-title").focus({ preventScroll: true });
}

addEventListener("hashchange", () => turn(false));
turn(true);

try {
  const reply = await fetch("game.json");
  if (!reply.ok) throw new Error(`game.json: ${reply.status}`);
  emails = await reply.json();
  document.querySelector(".inbox").replaceChildren(...EXAMPLES.map((name) => {
    const item = emails.find((email) => email.file === name);
    return make("li", {}, make("button", { type: "button", on: () => example(item) }, make("b", {}, item.seen.name), make("span", {}, item.seen.subject)));
  }));
  round();
} catch (error) {
  console.error(error);
  $("examples").hidden = true;
  $("round").replaceChildren(make("p", { class: "problem" }, "The emails of the game didn't load. Reload the page to try again."));
}
