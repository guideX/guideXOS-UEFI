[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$OutputRoot,
    [Parameter(Mandatory=$true)][string]$HostedImage,
    [string]$MsvcBin = 'C:\Program Files\Microsoft Visual Studio\18\Community\VC\Tools\MSVC\14.52.37025\bin\Hostx64\x64'
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$root = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$out = [IO.Path]::GetFullPath($OutputRoot)
if (Test-Path -LiteralPath $out) { throw "Output already exists: $out" }
$hosted = (Resolve-Path -LiteralPath $HostedImage).Path
if ((Get-FileHash -LiteralPath $hosted -Algorithm SHA256).Hash -ne
    'D11E4039C8ED04A34F08A9194705551238B9D3868AB8F2182CC48101AB5D736C') {
    throw 'Hosted fixture identity does not match the R19 evidence.'
}
$cl = Join-Path $MsvcBin 'cl.exe'
$link = Join-Path $MsvcBin 'link.exe'
$gpp = (Get-Command g++.exe -ErrorAction Stop).Source
foreach ($tool in @($cl, $link)) {
    if (!(Test-Path -LiteralPath $tool -PathType Leaf)) { throw "Missing tool: $tool" }
}
New-Item -ItemType Directory -Path $out | Out-Null
$obj = Join-Path $out 'native-fixture.obj'
$exe = Join-Path $out 'native-relocation-fixture.exe'
& $cl /nologo /c /Od /GS- /Zl "/Fo$obj" (Join-Path $root 'Tests/PeContract/native_relocation_fixture.c')
if ($LASTEXITCODE) { throw 'Native fixture compilation failed.' }
& $link /nologo /nodefaultlib /entry:FixtureEntry /subsystem:native /machine:x64 /fixed:no /dynamicbase /nxcompat /base:0x0000000180000000 /incremental:no /Brepro "/out:$exe" $obj
if ($LASTEXITCODE) { throw 'Native fixture link failed.' }
$previous = @{}
foreach ($key in @('PE_CONTRACT_DLL','PE_CONTRACT_FIXTURE','PE_CONTRACT_HOSTED','PYTHONDONTWRITEBYTECODE')) {
    $previous[$key] = [Environment]::GetEnvironmentVariable($key, 'Process')
}
try {
    $env:PE_CONTRACT_FIXTURE = $exe
    $env:PE_CONTRACT_HOSTED = $hosted
    $env:PYTHONDONTWRITEBYTECODE = '1'
    foreach ($config in @('debug','release')) {
        $flags = if ($config -eq 'debug') { @('-O0','-g') } else { @('-O2','-DNDEBUG') }
        $dll = Join-Path $out "pe-contract-$config.dll"
        & $gpp -std=c++17 -Wall -Wextra -Werror @flags -shared -static-libgcc -static-libstdc++ (Join-Path $root 'Tools/PeContract/pe_contract_bridge.cpp') -o $dll
        if ($LASTEXITCODE) { throw "Bridge compilation failed: $config" }
        $env:PE_CONTRACT_DLL = $dll
        & python (Join-Path $root 'Tests/PeContract/test_pe_contract.py') 2>&1 |
            Tee-Object (Join-Path $out "pe-tests-$config.log")
        if ($LASTEXITCODE) { throw "PE tests failed: $config" }
    }
    & python (Join-Path $root 'Tools/PeContract/inspect_pe.py') $exe --bridge $env:PE_CONTRACT_DLL --base 0x180100000 |
        Set-Content -Encoding utf8 (Join-Path $out 'native-inspection.json')
    if ($LASTEXITCODE) { throw 'Native fixture inspection failed.' }
} finally {
    foreach ($key in $previous.Keys) { [Environment]::SetEnvironmentVariable($key, $previous[$key], 'Process') }
}
$hashes = @(Get-ChildItem -LiteralPath $out -File | Sort-Object Name | ForEach-Object {
    [ordered]@{ file = $_.Name; bytes = $_.Length; sha256 = (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash }
})
$hashes | ConvertTo-Json -Depth 4 | Set-Content -Encoding utf8 (Join-Path $out 'sha256.json')
