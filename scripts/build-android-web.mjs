import { cp, mkdir, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const projectRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const apiBase = process.env.SKILLSYNC_API_BASE?.trim();

if (!apiBase) {
  throw new Error('Set SKILLSYNC_API_BASE to your deployed FastAPI HTTPS base URL before building the Android app.');
}

let parsedUrl;
try {
  parsedUrl = new URL(apiBase);
} catch {
  throw new Error('SKILLSYNC_API_BASE must be a valid HTTPS URL, for example https://api.example.com.');
}

if (parsedUrl.protocol !== 'https:' || parsedUrl.username || parsedUrl.password || parsedUrl.search || parsedUrl.hash) {
  throw new Error('SKILLSYNC_API_BASE must use HTTPS and must not contain credentials, a query, or a fragment.');
}

const normalizedApiBase = apiBase.replace(/\/+$/, '');
const webDir = path.join(projectRoot, 'www');

await cp(path.join(projectRoot, 'frontend'), webDir, { recursive: true, force: true });
await mkdir(path.join(webDir, 'js'), { recursive: true });
await writeFile(
  path.join(webDir, 'js', 'config.js'),
  `window.SKILLSYNC_API_BASE = ${JSON.stringify(normalizedApiBase)};\n`,
  'utf8',
);
