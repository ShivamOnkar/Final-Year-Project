#!/usr/bin/env node
/**
 * Cross-platform launcher for the hybrid-traffic stack.
 * Opens backend, frontend, and ai-services in separate terminal windows,
 * then opens the relevant URLs in the default browser.
 *
 * Supports: macOS (Terminal.app) and Windows (cmd.exe).
 */

const { spawn } = require("child_process");
const path = require("path");
const fs = require("fs");

const ROOT = __dirname;
const IS_WIN = process.platform === "win32";
const IS_MAC = process.platform === "darwin";

if (!IS_WIN && !IS_MAC) {
  console.error(`Unsupported platform: ${process.platform}. Only macOS and Windows are supported.`);
  process.exit(1);
}

const BACKEND_DIR  = path.join(ROOT, "backend");
const FRONTEND_DIR = path.join(ROOT, "frontend");
const AI_DIR       = path.join(ROOT, "ai-services");

const FRONTEND_URL = "http://localhost:3000";
const BACKEND_URL  = "http://localhost:5001/api/health";
const AI_DOCS_URL  = "http://localhost:8010/docs";

// --- Per-service shell commands ---------------------------------------------
// `BROWSER=none` stops react-scripts from auto-opening a tab so we can control
// browser tabs centrally below.

const backendCmd  = `npm run dev`;
const frontendCmd = IS_WIN
  ? `set BROWSER=none && npm start`
  : `BROWSER=none npm start`;

// AI service: activate venv, then run uvicorn with the OpenMP workaround.
const aiCmd = IS_WIN
  ? `venv\\Scripts\\activate.bat && set KMP_DUPLICATE_LIB_OK=TRUE && python -m uvicorn app:app --host 0.0.0.0 --port 8010`
  : `source venv/bin/activate && KMP_DUPLICATE_LIB_OK=TRUE python3 -m uvicorn app:app --host 0.0.0.0 --port 8010`;

// --- Terminal spawners ------------------------------------------------------

function openTerminalMac(title, cwd, cmd) {
  // Chain cd + command + exec $SHELL so the window stays open after the process exits.
  const fullCmd = `cd '${cwd.replace(/'/g, "'\\''")}' && echo '>>> ${title}' && ${cmd}; exec $SHELL`;
  // Escape double quotes and backslashes for embedding inside AppleScript "do script".
  const escaped = fullCmd.replace(/\\/g, "\\\\").replace(/"/g, '\\"');
  const script = `tell application "Terminal"
  activate
  do script "${escaped}"
end tell`;
  const child = spawn("osascript", ["-e", script], { stdio: "inherit" });
  child.on("error", (err) => console.error(`Failed to open Terminal: ${err.message}`));
}

function openTerminalWin(title, cwd, cmd) {
  // `start "Title" cmd /k "..."` opens a new console window; /k keeps it open after the command exits.
  // `start` is a cmd.exe builtin, so we invoke it through cmd /c.
  const full = `start "${title}" cmd /k "cd /d ${cwd} && echo ^>^>^> ${title} && ${cmd}"`;
  const child = spawn("cmd", ["/c", full], { stdio: "inherit", windowsVerbatimArguments: true });
  child.on("error", (err) => console.error(`Failed to open cmd window: ${err.message}`));
}

const openTerminal = IS_WIN ? openTerminalWin : openTerminalMac;

// --- Browser opener ---------------------------------------------------------

function openUrl(url) {
  if (IS_WIN) {
    // Empty "" is the window title arg for `start`, required when the URL has special chars.
    spawn("cmd", ["/c", `start "" "${url}"`], { stdio: "ignore", detached: true }).unref();
  } else {
    spawn("open", [url], { stdio: "ignore", detached: true }).unref();
  }
}

// --- Sanity checks ----------------------------------------------------------

for (const [label, dir] of [["backend", BACKEND_DIR], ["frontend", FRONTEND_DIR], ["ai-services", AI_DIR]]) {
  if (!fs.existsSync(dir)) {
    console.error(`Missing ${label} directory: ${dir}`);
    process.exit(1);
  }
}

const venvMarker = IS_WIN
  ? path.join(AI_DIR, "venv", "Scripts", "activate.bat")
  : path.join(AI_DIR, "venv", "bin", "activate");
if (!fs.existsSync(venvMarker)) {
  console.warn(`Warning: AI venv not found at ${venvMarker} — the ai-services window may fail.`);
}

// --- Launch -----------------------------------------------------------------

console.log("Launching backend...");
openTerminal("Backend (5001)", BACKEND_DIR, backendCmd);

console.log("Launching ai-services...");
openTerminal("AI Services (8010)", AI_DIR, aiCmd);

console.log("Launching frontend...");
openTerminal("Frontend (3000)", FRONTEND_DIR, frontendCmd);

const WARMUP_MS = 8000;
console.log(`Waiting ${WARMUP_MS / 1000}s for services to start...`);
setTimeout(() => {
  console.log("Opening browser tabs...");
  openUrl(FRONTEND_URL);
  openUrl(BACKEND_URL);
  openUrl(AI_DOCS_URL);

  console.log("");
  console.log("All services launching:");
  console.log(`  Frontend : ${FRONTEND_URL}`);
  console.log(`  Backend  : ${BACKEND_URL}`);
  console.log(`  AI Docs  : ${AI_DOCS_URL}`);
}, WARMUP_MS);
