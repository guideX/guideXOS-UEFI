[CmdletBinding()]
param([Parameter(Mandatory=$true)][string]$OutputRoot,
      [Parameter(Mandatory=$true)][string]$Fixture)
$ErrorActionPreference = 'Stop'
$out = [IO.Path]::GetFullPath($OutputRoot)
if (Test-Path -LiteralPath $out) { throw "Output exists: $out" }
New-Item -ItemType Directory -Path $out | Out-Null
$root = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$gpp = (Get-Command g++.exe -ErrorAction Stop).Source
$old = @{}
foreach ($key in @('REGISTRATION_DLL','PE_CONTRACT_FIXTURE','PYTHONDONTWRITEBYTECODE')) {
    $old[$key] = [Environment]::GetEnvironmentVariable($key,'Process')
}
try {
    $env:PE_CONTRACT_FIXTURE = (Resolve-Path -LiteralPath $Fixture).Path
    $env:PYTHONDONTWRITEBYTECODE = '1'
    foreach ($config in @('debug','release')) {
        $flags = if ($config -eq 'debug') { @('-O0','-g') } else { @('-O2','-DNDEBUG') }
        $dll = Join-Path $out "registration-$config.dll"
        & $gpp -std=c++17 -Wall -Wextra -Werror @flags -shared -static-libgcc -static-libstdc++ (Join-Path $root 'Tests/PeContract/registration_bridge.cpp') -o $dll
        if ($LASTEXITCODE) { throw "Build failed: $config" }
        $env:REGISTRATION_DLL = $dll
        & python (Join-Path $root 'Tests/PeContract/test_registration_r24.py') 2>&1 |
            Tee-Object (Join-Path $out "tests-$config.log")
        if ($LASTEXITCODE) { throw "Tests failed: $config" }
    }
} finally {
    foreach ($key in $old.Keys) { [Environment]::SetEnvironmentVariable($key,$old[$key],'Process') }
}
