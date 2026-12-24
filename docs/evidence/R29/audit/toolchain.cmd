@echo off
call "C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat" >nul
set VCToolsVersion
set WindowsSDKVersion
set WindowsSdkDir
where cl
where dotnet
dotnet --info
