@echo off
REM Windows wrapper — delegates to the cross-platform Node launcher.
cd /d "%~dp0"
node start-all.js %*
