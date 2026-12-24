@echo off
call "C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat" x64 >nul
if errorlevel 1 exit /b %errorlevel%
cd /d "C:\Users\guideX\.codex\worktrees\build-infra-r29\guideXOSUEFI_BUILD_INFRA_R29\out\r29\regressions\eh25"
cl /nologo /std:c++17 /EHsc /DNOMINMAX /DWIN32_LEAN_AND_MEAN /O2 /DNDEBUG /MT /D_ITERATOR_DEBUG_LEVEL=0 /Fe:"C:\Users\guideX\.codex\worktrees\build-infra-r29\guideXOSUEFI_BUILD_INFRA_R29\out\r29\regressions\eh25\eh-Release.exe" "C:\Users\guideX\.codex\worktrees\build-infra-r29\guideXOSUEFI_BUILD_INFRA_R29\Tests\NativeAotUnwind\bounded_eh_r25_tests.cpp" "D:\dev\guideXOSUEFI_BUILD_INFRA_R19\out\dotnet\r19-gc-eh-hosted-withvcvars-retry2\nuget-cache\runtime.win-x64.microsoft.dotnet.ilcompiler\9.0.0\sdk\Runtime.WorkstationGC.lib" ntdll.lib
if errorlevel 1 exit /b %errorlevel%
"C:\Users\guideX\.codex\worktrees\build-infra-r29\guideXOSUEFI_BUILD_INFRA_R29\out\r29\regressions\eh25\eh-Release.exe" "D:\dev\guideXOSUEFI_BUILD_INFRA_R19\out\dotnet\r19-gc-eh-hosted-withvcvars-retry2\publish\guideXOS.NativeAotGcEhFixture.exe" "D:\dev\guideXOSUEFI_BUILD_INFRA_R19\out\dotnet\r19-gc-eh-hosted-withvcvars-retry2\gc-eh-fixture.map"
exit /b %errorlevel%
