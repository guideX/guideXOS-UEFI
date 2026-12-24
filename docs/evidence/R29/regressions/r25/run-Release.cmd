@echo off
call "C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat" x64 >nul
if errorlevel 1 exit /b %errorlevel%
cd /d "C:\Users\guideX\.codex\worktrees\build-infra-r29\guideXOSUEFI_BUILD_INFRA_R29\out\r29\regressions\r25"
cl /nologo /std:c++17 /W4 /WX /EHsc /O2 /DNDEBUG /MD /Fe:"C:\Users\guideX\.codex\worktrees\build-infra-r29\guideXOSUEFI_BUILD_INFRA_R29\out\r29\regressions\r25\registration-Release.exe" "C:\Users\guideX\.codex\worktrees\build-infra-r29\guideXOSUEFI_BUILD_INFRA_R29\Tests\NativeAotUnwind\code_registration_r25_tests.cpp"
if errorlevel 1 exit /b %errorlevel%
"C:\Users\guideX\.codex\worktrees\build-infra-r29\guideXOSUEFI_BUILD_INFRA_R29\out\r29\regressions\r25\registration-Release.exe"
exit /b %errorlevel%
