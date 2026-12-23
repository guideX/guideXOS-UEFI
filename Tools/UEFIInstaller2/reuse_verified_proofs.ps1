[CmdletBinding()]
param([Parameter(Mandatory=$true)][ValidateSet(32,33,34,35)][int]$Phase,
      [string]$ReferenceRoot='D:\dev\GX37032R3',
      [string]$BuildRoot='D:\dev\GXINSTALLER2BUILD',
      [string]$EvidenceRoot='D:\dev\UEFI_INSTALLER2_ARTIFACTS')
$ErrorActionPreference='Stop'
$names=@{32='phase32-managed-open-document';33='phase33-managed-shell-action';
    34='phase34-managed-resource-read';35='phase35-managed-persistent-read'}
$paths=@('Tools/Phase26',"Tools/Phase$Phase",'GuideXos.User',
    'UserManagedOpenDocumentProof','UserManagedShellActionProof',
    'UserManagedResourceReadProof','UserManagedPersistentStorageProof')
$files=@(& git -C $BuildRoot ls-files -- @paths)
if ($LASTEXITCODE -ne 0) { throw 'Cannot enumerate source inputs.' }
foreach ($file in $files) {
    if ($file -match '__pycache__') { continue }
    $a=Join-Path $BuildRoot $file
    $b=Join-Path $ReferenceRoot $file
    if ($file -match '^Tools/Phase(32|33|34|35)/build_phase\d+_.*\.ps1$') {
        $original=Join-Path $EvidenceRoot "phase$($Matches[1])-original-build.ps1"
        if (Test-Path -LiteralPath $original) { $a=$original }
    }
    if (!(Test-Path -LiteralPath $b) -or
        (Get-FileHash -LiteralPath $a).Hash -ne (Get-FileHash -LiteralPath $b).Hash) {
        throw "Proof source differs: $file"
    }
}
$name=$names[$Phase]
$source=Join-Path $ReferenceRoot "out\dotnet\$name"
$dest=Join-Path $BuildRoot "out\dotnet\$name"
if (Test-Path -LiteralPath $dest) { throw "Proof destination already exists: $dest" }
$recordName="$name-build.json"
$record=Get-Content -LiteralPath (Join-Path $source $recordName) -Raw | ConvertFrom-Json
$inventory=@()
foreach ($payload in $record.payloads) {
    $exe=[string]$payload.path
    if (!$exe.StartsWith("$source\",[StringComparison]::OrdinalIgnoreCase) -or
        (Get-Item -LiteralPath $exe).Length -ne $payload.length -or
        (Get-FileHash -LiteralPath $exe).Hash -ne $payload.sha256) {
        throw "Proof payload hash or path mismatch: $exe"
    }
    $payloadRoot=Split-Path -Parent (Split-Path -Parent $exe)
    $map=Join-Path $payloadRoot 'guidexos.map'
    $rsp=Join-Path $payloadRoot 'obj\Release\net9.0\guidexos-x64\native\link.rsp'
    if (!(Test-Path -LiteralPath $rsp)) {
        $rsp=Join-Path $payloadRoot 'obj\x64\Release\net9.0\guidexos-x64\native\link.rsp'
    }
    foreach ($file in @($exe,$map,$rsp)) {
        if (!(Test-Path -LiteralPath $file -PathType Leaf)) { throw "Missing proof input $file" }
        $relative=$file.Substring($source.Length+1)
        $target=Join-Path $dest $relative
        [IO.Directory]::CreateDirectory((Split-Path -Parent $target)) | Out-Null
        Copy-Item -LiteralPath $file -Destination $target
        $hash=(Get-FileHash -LiteralPath $file).Hash
        if ((Get-FileHash -LiteralPath $target).Hash -ne $hash) { throw "Copy mismatch: $file" }
        $inventory+=@{source=$file; destination=$target; sha256=$hash}
    }
}
$raw=Get-Content -LiteralPath (Join-Path $source $recordName) -Raw
$raw=$raw.Replace($ReferenceRoot.Replace('\','\\'),$BuildRoot.Replace('\','\\'))
[IO.File]::WriteAllText((Join-Path $dest $recordName),$raw,[Text.UTF8Encoding]::new($false))
@{phase=$Phase; source=$source; sourceFilesCompared=$files.Count; files=$inventory} |
    ConvertTo-Json -Depth 8 | Set-Content (Join-Path $EvidenceRoot "phase$Phase-reused-proof.json")
$global:LASTEXITCODE=0
