param([Parameter(Mandatory=$true)][string]$OutputRoot)
$ErrorActionPreference='Stop'
$root=(Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$out=[IO.Path]::GetFullPath($OutputRoot)
if (Test-Path -LiteralPath $out) { throw "Output exists: $out" }
New-Item -ItemType Directory -Path $out | Out-Null
$vcvars='C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat'
foreach ($config in @('debug','release')) {
    $flags=if ($config -eq 'debug') {'/Od /Zi'} else {'/O2 /DNDEBUG'}
    $cmdfile=Join-Path $out "$config.cmd"
    $exe=Join-Path $out "$config.exe"
    $test=Join-Path $PSScriptRoot 'elf_loader_capture_integration_tests.cpp'
    $loader=Join-Path $root 'guideXOSBootLoader/elf.cpp'
    $paging=Join-Path $root 'guideXOSBootLoader/paging.cpp'
    $inc=Join-Path $root 'edk2-master/MdePkg/Include'
    @('@echo off', ('call "{0}" x64 >nul' -f $vcvars), 'if errorlevel 1 exit /b %errorlevel%', ('cd /d "{0}"' -f $out), ('cl /nologo /std:c++17 /EHsc {0} /I"{1}" /I"{1}\X64" "{2}" "{3}" "{4}" /Fe:"{5}"' -f $flags,$inc,$test,$loader,$paging,$exe), 'if errorlevel 1 exit /b %errorlevel%', ('"{0}"' -f $exe), 'exit /b %errorlevel%') | Set-Content -Encoding ascii $cmdfile
    & cmd.exe /d /s /c $cmdfile
    if ($LASTEXITCODE -ne 0) { throw "Integration failed: $config" }
}
