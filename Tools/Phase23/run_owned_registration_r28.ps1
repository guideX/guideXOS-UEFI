[CmdletBinding()]
param([Parameter(Mandatory=$true)][string]$OutputRoot)
$ErrorActionPreference = 'Stop'
$out = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputRoot)
if (Test-Path -LiteralPath $out) { throw 'Output already exists' }
New-Item -ItemType Directory -Path $out | Out-Null
$source = (Resolve-Path (Join-Path $PSScriptRoot '../../Tests/NativeAotUnwind/owned_registration_r28_tests.cpp')).Path
$vcvars = 'C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat'
foreach ($config in @('Debug','Release')) {
    $flags = if ($config -eq 'Debug') { '/Od /Zi /MDd' } else { '/O2 /DNDEBUG /MD' }
    $exe = Join-Path $out "owned-$config.exe"
    $batch = Join-Path $out "build-$config.cmd"
    @('@echo off', ('call "' + $vcvars + '" x64 >nul'), 'if errorlevel 1 exit /b %errorlevel%',
      ('cd /d "' + $out + '"'),
      ('cl /nologo /std:c++17 /EHsc /W4 /WX ' + $flags + ' /Fe:"' + $exe + '" "' + $source + '"'),
      'exit /b %errorlevel%') | Set-Content -Encoding ASCII -LiteralPath $batch
    $ErrorActionPreference = 'Continue'
    & cmd.exe /d /s /c ('"' + $batch + '"') *> (Join-Path $out "build-$config.log")
    $code = $LASTEXITCODE
    $ErrorActionPreference = 'Stop'
    if ($code) { throw "Compile failed $config ($code)" }
    & $exe | Tee-Object -FilePath (Join-Path $out "run-$config.log")
    if ($LASTEXITCODE) { throw "Test failed $config ($LASTEXITCODE)" }
}
