@echo off
call "C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat" x64 >nul
if errorlevel 1 exit /b %errorlevel%
"C:\Program Files\Microsoft Visual Studio\18\Community\VC\Tools\MSVC\14.52.37025\bin\Hostx64\x64\cl.exe" @"C:\Users\guideX\.codex\worktrees\build-infra-r29\guideXOSUEFI_BUILD_INFRA_R29\out\r29\regressions\consumer27\compile.rsp"
exit /b %errorlevel%