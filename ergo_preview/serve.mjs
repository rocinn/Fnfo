import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { extname, join, normalize, resolve, sep } from 'node:path';

const args = process.argv.slice(2);
let host = process.env.HOST || '127.0.0.1';
let port = Number(process.env.PORT || 7205);

for (let i = 0; i < args.length; i++) {
  const a = args[i];
  if (a === '--host' || a === '-H') host = args[++i];
  else if (a === '--port' || a === '-p') port = Number(args[++i]);
  else if (a.startsWith('--host=')) host = a.slice(7);
  else if (a.startsWith('--port=')) port = Number(a.slice(7));
  else if (/^\d+$/.test(a)) port = Number(a);
}

const root = resolve(fileURLToPath(new URL('.', import.meta.url)));
const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.mjs': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.stl': 'model/stl',
  '.3mf': 'application/vnd.ms-package.3dmanufacturing',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.webp': 'image/webp',
  '.scad': 'text/plain; charset=utf-8',
  '.txt': 'text/plain; charset=utf-8',
  '.zip': 'application/zip',
  '.md': 'text/plain; charset=utf-8',
};

createServer(async (req, res) => {
  try {
    let p = decodeURIComponent(new URL(req.url, 'http://localhost').pathname);
    if (p === '/') p = '/index.html';
    const file = resolve(join(root, normalize(p)));
    if (file !== root && !file.startsWith(root + sep) && !file.startsWith(root + '/')) {
      res.writeHead(403);
      res.end('forbidden');
      return;
    }
    const data = await readFile(file);
    res.writeHead(200, {
      'Content-Type': MIME[extname(file).toLowerCase()] || 'application/octet-stream',
      'Cache-Control': 'no-store',
    });
    res.end(data);
  } catch {
    res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' });
    res.end('not found');
  }
}).listen(port, host, () => {
  console.log(`Fnfo 人体工学斜屏预研工作台: http://${host}:${port}/`);
});
