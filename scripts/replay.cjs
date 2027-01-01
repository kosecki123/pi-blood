// Optional QA dependency, only used to interpret terminal output in tests.
const { Terminal } = require("../.local/emulators/node_modules/@xterm/headless");
const { Unicode11Addon } = require("../.local/emulators/node_modules/@xterm/addon-unicode11");
const fs = require("node:fs");
const assert = require("node:assert/strict");
const input = JSON.parse(fs.readFileSync(0, "utf8"));
async function replay(steps) {
  const term = new Terminal({cols: 100, rows: 30, allowProposedApi: true});
  term.loadAddon(new Unicode11Addon());
  term.unicode.activeVersion = "11";
  const frames = [];
  for (const {cols, rows, wire, contains, screen} of steps) {
    if (cols) term.resize(cols, rows);
    await new Promise(resolve => term.write(Buffer.from(wire,"base64"),resolve));
    const b = term.buffer.active;
    const lines = [];
    for(let i=0;i<term.rows;i++)
      lines.push(b.getLine(i + b.baseY)?.translateToString(true, 0, term.cols) || "");
    const text = lines.join("\n");
    if (screen) assert.equal(b.type,screen);
    if(contains) for(const s of contains) assert(text.includes(s), JSON.stringify([s,text]));
    frames.push({screen:b.type, x:b.cursorX, y:b.cursorY, text});
  }
  term.dispose();
  return frames;
}
(async () => {
  const output = {};
  for (const [key,steps] of Object.entries(input)) output[key] = await replay(steps);
  console.log(JSON.stringify(output));
})().catch(e=>{console.error(e.message);process.exitCode=1});
