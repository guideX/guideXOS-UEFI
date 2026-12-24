@echo off
call "C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat" x64 >nul
if errorlevel 1 exit /b %errorlevel%
cd /d "C:\Users\guideX\.codex\worktrees\build-infra-r29\guideXOSUEFI_BUILD_INFRA_R29\out\r29\authentic"
cl /nologo /std:c++17 /EHsc /W4 /O2 /DNDEBUG /MD /Fe:"C:\Users\guideX\.codex\worktrees\build-infra-r29\guideXOSUEFI_BUILD_INFRA_R29\out\r29\authentic\unwind-Release.exe" "C:\Users\guideX\.codex\worktrees\build-infra-r29\guideXOSUEFI_BUILD_INFRA_R29\Tests\NativeAotUnwind\authentic_unwind_r28.cpp" ntdll.lib
exit /b %errorlevel%
