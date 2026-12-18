@echo off
setlocal
cd /d "%~dp0\..\.."
set "ROOT=%CD%"
set "OUT=%ROOT%\out\recovery4r5r6\final"
if not exist "%OUT%" mkdir "%OUT%"
set "DOTNET_CLI_HOME=%OUT%\dotnet-home"
set "DOTNET_CLI_TELEMETRY_OPTOUT=1"
set "MSBUILDDISABLENODEREUSE=1"
call "C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat" > "%OUT%\vcvars.log" 2>&1
if errorlevel 1 exit /b %errorlevel%
dotnet publish guideXOS\guideXOS.csproj -c Release --no-restore -m:1 -nr:false -p:UseSharedCompilation=false -p:SkipISO=true -p:UefiDiagnosticMode=ExperimentalResolverAdmission -p:IntermediateOutputPath="%OUT%/obj/" -p:BaseOutputPath="%OUT%/bin/" -p:KernelLinkMapPath="%OUT%/Kernel.map" > "%OUT%\kernel-build.log" 2>&1
exit /b %errorlevel%
