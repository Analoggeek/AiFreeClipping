/* Run backend tests with the project venv or the platform's Python launcher. */
const { spawnSync } = require('child_process');
const fs = require('fs');
const path = require('path');

const root = path.join(__dirname, '..');
const localPython = process.platform === 'win32'
  ? path.join(root, '.venv', 'Scripts', 'python.exe')
  : path.join(root, '.venv', 'bin', 'python');
const python = fs.existsSync(localPython)
  ? localPython
  : (process.env.PYTHON || (process.platform === 'win32' ? 'python' : 'python3'));
const result = spawnSync(python, ['-m', 'pytest', '-q', ...process.argv.slice(2)], {
  cwd: root,
  env: process.env,
  stdio: 'inherit',
  shell: false,
});
if (result.error) {
  console.error(`Could not run ${python}: ${result.error.message}`);
  console.error('Install Python 3.11+ and backend/requirements.txt, then retry.');
  process.exit(1);
}
process.exit(result.status === null ? 1 : result.status);
