@echo off
setlocal
if exist "%~dp0runtime\python.exe" (
  "%~dp0runtime\python.exe" -B -X utf8 "%~dp0ani.py"
) else (
  py -3 -B -X utf8 "%~dp0ani.py"
)
