// Minimal static server for the renderer and the viewer: serves this folder, node_modules and one frame script.
import { createServer } from "node:http";
import { readFile } from "node:fs/promises";
import { extname, join, normalize, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = fileURLToPath(new URL(".", import.meta.url));
const TYPES = { ".html": "text/html", ".js": "text/javascript", ".mjs": "text/javascript", ".json": "application/json" };

export function serve({ scriptPath, port = 0, host = "127.0.0.1" }) {
  const server = createServer(async (req, res) => {
    const url = new URL(req.url, "http://x").pathname;
    try {
      const file = url === "/frame-script.json" ? resolve(scriptPath) : resolve(HERE, normalize(`.${url === "/" ? "/viewer.html" : url}`));
      if (url !== "/frame-script.json" && !file.startsWith(HERE)) throw new Error("outside root");
      const body = await readFile(file);
      res.writeHead(200, { "content-type": TYPES[extname(file)] ?? "application/octet-stream", "cache-control": "no-store" });
      res.end(body);
    } catch {
      res.writeHead(404).end("not found");
    }
  });
  return new Promise((ok) => server.listen(port, host, () => ok({ server, port: server.address().port })));
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const [scriptPath, port] = process.argv.slice(2);
  if (!scriptPath) {
    console.error("usage: node server.mjs <frame-script.json> [port]");
    process.exit(2);
  }
  const { port: bound } = await serve({ scriptPath, port: Number(port ?? 8765) });
  console.log(`viewer: http://127.0.0.1:${bound}/`);
}
