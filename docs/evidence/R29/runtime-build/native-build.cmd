@echo off
call "C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat" >nul
if errorlevel 1 exit /b %errorlevel%
set VisualStudioVersion=17.0
set SkipVCEnvInit=1
set NumberOfCores=1
cd /d "D:\dev\BUILD_INFRA_R29_runtime\src\coreclr"
call build-runtime.cmd -x64 -Release -component nativeaot -os guidexos -outputrid guidexos-x64
exit /b %errorlevel%
