@echo off
call "C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat" >nul
if errorlevel 1 exit /b %errorlevel%
"C:\mingw64\bin\cmake.exe" --build "D:\dev\BUILD_INFRA_R29_runtime\artifacts\obj\coreclr\guidexos.x64.Release" --target Runtime.WorkstationGC bootstrapper Runtime.VxsortDisabled standalonegc-disabled zlibstatic.lib -j 2
exit /b %errorlevel%
