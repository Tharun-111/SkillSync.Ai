import { existsSync } from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const projectRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');

function run(command) {
  const result = spawnSync(command, {
    cwd: projectRoot,
    env: process.env,
    shell: true,
    stdio: 'inherit',
  });

  if (result.error) {
    throw result.error;
  }
  if (result.status !== 0) {
    process.exit(result.status ?? 1);
  }
}

run('npm run build:android-web');

if (!existsSync(path.join(projectRoot, 'android'))) {
  run('npx cap add android');
}

run('npx cap sync android');
run(process.platform === 'win32' ? 'android\\gradlew.bat assembleDebug' : './android/gradlew assembleDebug');

console.log(`APK created at ${path.join(projectRoot, 'android', 'app', 'build', 'outputs', 'apk', 'debug', 'app-debug.apk')}`);
