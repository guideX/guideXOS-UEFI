[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$R18Root,
    [Parameter(Mandatory=$true)][string]$OutputRoot,
    [string]$Linker = 'C:\Program Files\Microsoft Visual Studio\18\Community\VC\Tools\MSVC\14.52.37025\bin\Hostx64\x64\link.exe'
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$r18 = (Resolve-Path -LiteralPath $R18Root).Path
$out = [IO.Path]::GetFullPath($OutputRoot)
if (Test-Path -LiteralPath $out) { throw "Output already exists: $out" }
$runtime = Join-Path $r18 'out/rt'
$commit = (& git -C $runtime rev-parse HEAD).Trim()
if ($LASTEXITCODE -or $commit -ne '9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3') {
    throw 'Unexpected pinned runtime commit.'
}
$before = [string]::Join([Environment]::NewLine, @(& git -C $runtime status --porcelain)
)
if ($LASTEXITCODE) { throw 'Cannot read runtime status.' }
$ilc = Join-Path $r18 'out/dotnet/phase23-private-ilc/ilc-published/ilc.exe'
$manifest = Join-Path $r18 'out/dotnet/phase23-runtime-pack/guidexos-runtime-pack.manifest.json'
$native = Join-Path $r18 'out/dotnet/phase23-user-managed-proof/obj/Release/net9.0/guidexos-x64/native'
$ilcRsp = Join-Path $native 'guideXOS.UserManagedProof.ilc.rsp'
$linkRsp = Join-Path $native 'link.rsp'
$object = Join-Path $native 'guideXOS.UserManagedProof.obj'
$expected = @{
    $ilc = '268E0499447281B75ACBB6935DA5E710190D84285D16E38AF96E610786F1775D'
    $manifest = '13DB3AB60EE4419BBD3EC73E684E8F773ADB4AB37DD20C722C3E251770F2C77D'
    $ilcRsp = 'B95D0D317D94A1812A362907C43C9B581C69C814F4834DD72C3ABCF88CC9257E'
    $linkRsp = '4A4081A097542A7B0745A367CD9D79F59D87C8C809BACDA8775D5F9AE303A490'
    $object = 'E9A9FA3183A8EA2209964C3491D76C2327B93B1EEF7EACEA0FCB46667DA9363E'
}
foreach ($path in $expected.Keys) {
    if ((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ne $expected[$path]) {
        throw "Input identity mismatch: $path"
    }
}
$manifestData = Get-Content -LiteralPath $manifest -Raw | ConvertFrom-Json
if ($manifestData.target -ne 'guidexos-x64' -or $manifestData.stockWinX64Fallback) {
    throw 'Unexpected target pack.'
}
foreach ($asset in $manifestData.assets) {
    if ((Get-FileHash -LiteralPath $asset.source -Algorithm SHA256).Hash -ne $asset.sha256) {
        throw "Target asset identity mismatch: $($asset.source)"
    }
}
$originalLink = Get-Content -LiteralPath $linkRsp
if ($originalLink -match '(?i)/force|/alternatename') { throw 'Forbidden link option.' }
if (!($originalLink -contains '/fixed')) { throw 'Expected fixed-base baseline.' }
New-Item -ItemType Directory -Path $out | Out-Null
$ilcLines = (Get-Content -LiteralPath $ilcRsp) -replace '^-o:.*$',("-o:" + (Join-Path $out 'target-proof.obj'))
$ilcLines = $ilcLines -replace '^--map:.*$',("--map:" + (Join-Path $out 'target-proof.map.xml'))
$ilcLines = $ilcLines -replace '^--exportsfile:.*$',("--exportsfile:" + (Join-Path $out 'target-proof.def'))
$ilcOut = Join-Path $out 'target-proof.ilc.rsp'
[IO.File]::WriteAllLines($ilcOut, [string[]]$ilcLines, [Text.UTF8Encoding]::new($false))
& $ilc "@$ilcOut" 2>&1 | Tee-Object (Join-Path $out 'ilc.log')
if ($LASTEXITCODE) { throw 'Private ILC failed.' }
if ((Get-FileHash (Join-Path $out 'target-proof.obj') -Algorithm SHA256).Hash -ne $expected[$object]) {
    throw 'Recompiled COFF object differs from the accepted target object.'
}
$lines = foreach ($line in $originalLink) {
    if ($line -eq '/fixed') { '/fixed:no'; '/dynamicbase' }
    elseif ($line -match '^/OUT:') { '/OUT:"' + (Join-Path $out 'target-probe.exe') + '"' }
    elseif ($line -match '^/MAP:') { '/MAP:"' + (Join-Path $out 'target-probe.map') + '"' }
    elseif ($line -match '^/DEF:') { '/DEF:"' + (Join-Path $out 'target-proof.def') + '"' }
    elseif ($line -match '^"[^"]*guideXOS.UserManagedProof.obj"$') { '"' + (Join-Path $out 'target-proof.obj') + '"' }
    else { $line }
}
$linkOut = Join-Path $out 'target-probe.rsp'
[IO.File]::WriteAllLines($linkOut, [string[]]$lines, [Text.Encoding]::ASCII)
$fixedLines = foreach ($line in $lines) {
    if ($line -eq '/fixed:no') { '/fixed' }
    elseif ($line -eq '/dynamicbase') { continue }
    elseif ($line -match '^/OUT:') { '/OUT:"' + (Join-Path $out 'target-fixed.exe') + '"' }
    elseif ($line -match '^/MAP:') { '/MAP:"' + (Join-Path $out 'target-fixed.map') + '"' }
    else { $line }
}
$fixedRsp = Join-Path $out 'target-fixed.rsp'
[IO.File]::WriteAllLines($fixedRsp, [string[]]$fixedLines, [Text.Encoding]::ASCII)
$fixedLog = Join-Path $out 'target-fixed.log'
& $Linker "@$fixedRsp" 2>&1 | Tee-Object $fixedLog
$fixedExit = $LASTEXITCODE
if ($fixedExit -eq 0 -or (Test-Path (Join-Path $out 'target-fixed.exe')) -or
    (Get-Content -LiteralPath $fixedLog -Raw) -notmatch 'LNK2019.*RhRegisterOSModule') {
    throw 'Unexpected fixed-base link result. Preserve evidence for review.'
}
$log = Join-Path $out 'target-probe.log'
& $Linker "@$linkOut" 2>&1 | Tee-Object $log
$exit = $LASTEXITCODE
$after = [string]::Join([Environment]::NewLine, @(& git -C $runtime status --porcelain))
if ($LASTEXITCODE -or $after -cne $before) { throw 'Runtime status changed during probe.' }
if ($exit -eq 0 -or (Test-Path (Join-Path $out 'target-probe.exe')) -or
    (Get-Content -LiteralPath $log -Raw) -notmatch 'LNK2019.*RhRegisterOSModule') {
    throw 'Unexpected target link result. Preserve evidence for review.'
}
[ordered]@{ runtimeCommit = $commit; runtimeStatusEntries = @(& git -C $runtime status --porcelain).Count
    runtimeStatusUnchanged = $true; linkExit = $exit; fixedLinkExit = $fixedExit; targetImageProduced = $false
    inputs = $expected; objectSha256 = (Get-FileHash (Join-Path $out 'target-proof.obj') -Algorithm SHA256).Hash
} | ConvertTo-Json -Depth 5 | Set-Content -Encoding utf8 (Join-Path $out 'probe.json')
