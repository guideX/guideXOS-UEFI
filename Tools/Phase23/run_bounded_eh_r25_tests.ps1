[CmdletBinding()]
param([Parameter(Mandatory=$true)][string]$FixtureRoot,
      [Parameter(Mandatory=$true)][string]$OutputRoot)
$ErrorActionPreference = 'Stop'
$out = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputRoot)
if (Test-Path -LiteralPath $out) { throw "Output exists: $out" }
$root = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$fixture = Join-Path $FixtureRoot 'publish/guideXOS.NativeAotGcEhFixture.exe'
$map = Join-Path $FixtureRoot 'gc-eh-fixture.map'
$archive = Join-Path $FixtureRoot 'nuget-cache/runtime.win-x64.microsoft.dotnet.ilcompiler/9.0.0/sdk/Runtime.WorkstationGC.lib'
if ((Get-FileHash -LiteralPath $fixture -Algorithm SHA256).Hash -ne
    'D11E4039C8ED04A34F08A9194705551238B9D3868AB8F2182CC48101AB5D736C') { throw 'Fixture mismatch' }
foreach ($config in @('Debug','Release')) {
    if (!(Test-Path $out)) { New-Item -ItemType Directory $out | Out-Null }
    $flags = if ($config -eq 'Debug') { '/Od /Zi /MT /D_ITERATOR_DEBUG_LEVEL=0' } else { '/O2 /DNDEBUG /MT /D_ITERATOR_DEBUG_LEVEL=0' }
    $exe = Join-Path $out "eh-$config.exe"
    $source = Join-Path $root 'Tests/NativeAotUnwind/bounded_eh_r25_tests.cpp'
    $batch = Join-Path $out "run-$config.cmd"
    $vcvars = 'C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat'
    @('@echo off', ('call "' + $vcvars + '" x64 >nul'), 'if errorlevel 1 exit /b %errorlevel%',
      ('cd /d "' + $out + '"'),
      ('cl /nologo /std:c++17 /EHsc /DNOMINMAX /DWIN32_LEAN_AND_MEAN ' + $flags +
        ' /Fe:"' + $exe + '" "' + $source + '" "' + $archive + '" ntdll.lib'),
      'if errorlevel 1 exit /b %errorlevel%', ('"' + $exe + '" "' + $fixture + '" "' + $map + '"'),
      'exit /b %errorlevel%') | Set-Content -LiteralPath $batch -Encoding ASCII
    & cmd.exe /d /s /c ('"' + $batch + '"') 2>&1 | Tee-Object (Join-Path $out "tests-$config.log")
    if ($LASTEXITCODE) { throw "EH qualification failed: $config" }
}
