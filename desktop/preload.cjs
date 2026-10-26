const { contextBridge } = require('electron');

const configuredBase = process.env.SKILLSYNC_API_BASE || 'http://127.0.0.1:8000';
let apiBase = '';
try {
  const url = new URL(configuredBase);
  if (['http:', 'https:'].includes(url.protocol) && !url.username && !url.password) {
    apiBase = url.origin + url.pathname.replace(/\/+$/, '');
  }
} catch {
  // Leave the API base empty so the UI shows its normal connection error.
}

contextBridge.exposeInMainWorld('SKILLSYNC_API_BASE', apiBase);
