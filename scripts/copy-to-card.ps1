# Copies BMO files to an ALREADY FLASHED Raspberry Pi OS boot partition. Never formats.
param([Parameter(Mandatory=$true)][ValidatePattern('^[D-Zd-z]$')][string]$DriveLetter)
$ErrorActionPreference = 'Stop'
$bmoVolume = Get-Volume -DriveLetter $DriveLetter
$bmoPartition = Get-Partition -DriveLetter $DriveLetter
$bmoDisk = Get-Disk -Number $bmoPartition.DiskNumber
if ($bmoDisk.IsBoot -or $bmoDisk.IsSystem -or $bmoDisk.BusType -ne 'USB') {
    throw 'This script only copies to a non-system USB card reader.'
}
if ($bmoVolume.FileSystemLabel -notin @('bootfs','boot') -or $bmoVolume.FileSystem -notmatch '^FAT') {
    throw 'Flash Raspberry Pi OS first. Expected FAT bootfs/boot volume; Batocera is not accepted.'
}
$bmoCardRoot = "${DriveLetter}:\"
if (!(Test-Path -LiteralPath (Join-Path $bmoCardRoot 'config.txt')) -or
    !(Test-Path -LiteralPath (Join-Path $bmoCardRoot 'cmdline.txt'))) {
    throw 'Raspberry Pi boot files were not found.'
}
$bmoPackageRoot = Split-Path -Parent $PSScriptRoot
$bmoCopyTarget = Join-Path $bmoCardRoot 'bmo-os'
if (Test-Path -LiteralPath $bmoCopyTarget) { throw 'bmo-os already exists on this card. Rename it before copying again.' }
$bmoRequired = (Get-ChildItem -LiteralPath $bmoPackageRoot -Recurse -File | Measure-Object Length -Sum).Sum
if ($bmoVolume.SizeRemaining -lt ($bmoRequired + 16MB)) { throw 'Not enough free space on boot partition.' }
New-Item -ItemType Directory -Path $bmoCopyTarget | Out-Null
Get-ChildItem -LiteralPath $bmoPackageRoot | ForEach-Object {
    Copy-Item -LiteralPath $_.FullName -Destination $bmoCopyTarget -Recurse
}
Get-ChildItem -LiteralPath $bmoPackageRoot -Recurse -File | ForEach-Object {
    $bmoRelative = $_.FullName.Substring($bmoPackageRoot.Length).TrimStart('\')
    $bmoCopied = Join-Path $bmoCopyTarget $bmoRelative
    if ((Get-FileHash -LiteralPath $_.FullName).Hash -ne (Get-FileHash -LiteralPath $bmoCopied).Hash) {
        throw "Copy verification failed: $bmoRelative"
    }
}
& python (Join-Path $bmoCopyTarget 'scripts/enable-firstboot.py') $bmoCardRoot
if ($LASTEXITCODE -ne 0) { throw 'Files copied, but automatic first-boot setup was not enabled. Do not eject yet.' }
Write-Host 'BMO files copied, verified, and automatic first-boot installation enabled.'
Write-Host 'Safely eject, boot the Pi with internet, and leave it powered while setup runs and reboots.'
