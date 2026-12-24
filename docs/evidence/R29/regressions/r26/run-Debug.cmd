@echo off
call "C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat" x64 >nul
if errorlevel 1 exit /b %errorlevel%
cd /d "C:\Users\guideX\.codex\worktrees\build-infra-r29\guideXOSUEFI_BUILD_INFRA_R29\out\r29\regressions\r26"
cl /nologo /std:c++17 /W4 /WX /EHsc /Od /Zi /MDd /Fe:"C:\Users\guideX\.codex\worktrees\build-infra-r29\guideXOSUEFI_BUILD_INFRA_R29\out\r29\regressions\r26\gc-gap-Debug.exe" "C:\Users\guideX\.codex\worktrees\build-infra-r29\guideXOSUEFI_BUILD_INFRA_R29\Tests\NativeAotUnwind\r26_gc_envelope_gap.cpp"
if errorlevel 1 exit /b %errorlevel%
"C:\Users\guideX\.codex\worktrees\build-infra-r29\guideXOSUEFI_BUILD_INFRA_R29\out\r29\regressions\r26\gc-gap-Debug.exe"
exit /b %errorlevel%
