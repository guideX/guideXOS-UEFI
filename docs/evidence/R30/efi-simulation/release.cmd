@echo off
call "C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat" x64 >nul
if errorlevel 1 exit /b %errorlevel%
cd /d "D:\dev\BUILD_INFRA_R30_LOADER_evidence\efi-simulation"
cl /nologo /std:c++17 /EHsc /O2 /DNDEBUG /I"D:\dev\guideXOSUEFI_BUILD_INFRA_R30_LOADER\edk2-master\MdePkg\Include" /I"D:\dev\guideXOSUEFI_BUILD_INFRA_R30_LOADER\edk2-master\MdePkg\Include\X64" "D:\dev\guideXOSUEFI_BUILD_INFRA_R30_LOADER\Tests\NativeAotUnwind\elf_loader_capture_integration_tests.cpp" "D:\dev\guideXOSUEFI_BUILD_INFRA_R30_LOADER\guideXOSBootLoader\elf.cpp" "D:\dev\guideXOSUEFI_BUILD_INFRA_R30_LOADER\guideXOSBootLoader\paging.cpp" /Fe:"D:\dev\BUILD_INFRA_R30_LOADER_evidence\efi-simulation\release.exe"
if errorlevel 1 exit /b %errorlevel%
"D:\dev\BUILD_INFRA_R30_LOADER_evidence\efi-simulation\release.exe"
exit /b %errorlevel%
