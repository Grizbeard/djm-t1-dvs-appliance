# Prepare a freshly flashed Raspberry Pi OS Lite card for pi/lean/provision.sh,
# on the PC, before its first boot (docs/lean-build.md, pi/lean/README.md):
#
#   - keep the first boot from growing the system partition over the whole card,
#     which would leave no room for /data: `resize` comes out of cmdline.txt,
#     and cloud-init's growpart and resize_rootfs are switched off;
#   - put the SSH key line of user-data in single quotes. Raspberry Pi Imager
#     double-quotes it, and a key comment with a backslash (a Windows domain
#     login such as DOMAIN\user@host) is then an invalid YAML escape: cloud-init
#     reads nothing, so there is no user, no Wi-Fi and no SSH;
#   - give the user passwordless sudo, which provisioning over SSH needs;
#   - check user-data and network-config parse, with the YAML parser cloud-init
#     uses (PyYAML, in WSL), without printing either: they hold credentials;
#   - flush the card's write cache, so it can be pulled.
#
#   powershell -ExecutionPolicy Bypass -File pc\prep-card.ps1
#
# The boot partition is found by its label, bootfs, with or without a drive
# letter. The originals are kept in %TEMP%\prep-card-<time>.
#
# SPDX-License-Identifier: MIT

param([string]$BootPath)   # a folder holding the boot files instead, for testing
$ErrorActionPreference = 'Stop'
if ($BootPath) { $vols = @(); $p = (Resolve-Path -LiteralPath $BootPath).Path.TrimEnd('\') + '\' }
else {
    $vols = @(Get-Volume -FileSystemLabel bootfs -ErrorAction SilentlyContinue)
    if ($vols.Count -ne 1) { throw "expected exactly one volume labelled bootfs, found $($vols.Count)" }
    $p = $vols[0].Path
}
foreach ($f in 'cmdline.txt', 'user-data', 'network-config', 'meta-data') {
    if (-not (Test-Path -LiteralPath ($p + $f))) { throw "$f is missing: was this card flashed by Imager with settings?" }
}
$bk = Join-Path $env:TEMP ("prep-card-" + (Get-Date -Format yyyyMMdd-HHmmss))
New-Item -ItemType Directory -Force $bk | Out-Null
foreach ($f in 'cmdline.txt', 'user-data', 'meta-data') { Copy-Item -LiteralPath ($p + $f) -Destination (Join-Path $bk $f) }
$enc = New-Object System.Text.UTF8Encoding($false)

$cmd = [IO.File]::ReadAllText($p + 'cmdline.txt')
$cmd2 = $cmd -replace ' resize(?=\s|$)', ''
if ($cmd2 -ne $cmd) { [IO.File]::WriteAllText($p + 'cmdline.txt', $cmd2, $enc); 'cmdline.txt: resize removed' }
else { 'cmdline.txt: no resize (already done?)' }

$ud = [IO.File]::ReadAllText($p + 'user-data')
$nl = if ($ud -match "`r`n") { "`r`n" } else { "`n" }
if ($ud -notmatch '(?m)^growpart:') {
    $ud = $ud -replace '(?m)^(manage_resolv_conf: false)', ('$1' + $nl + $nl +
        '# Leave the root partition at the image size: provisioning grows it to a' + $nl +
        '# fixed size and puts a /data partition after it (docs/lean-build.md).' + $nl +
        'growpart:' + $nl + '  mode: "off"' + $nl + 'resize_rootfs: false')
    if ($ud -notmatch '(?m)^growpart:') { throw 'could not place growpart in user-data (no manage_resolv_conf line)' }
    'user-data: growpart and resize_rootfs off'
}
$ud2 = [regex]::Replace($ud, '(?m)^(\s*-\s*)"(ssh-[^"]*)"\s*$', {
    param($m) $m.Groups[1].Value + "'" + ($m.Groups[2].Value -replace "'", "''") + "'" })
if ($ud2 -ne $ud) { 'user-data: SSH key line single-quoted' }

# Imager writes `sudo: null` for its user: sudo then asks for a password, and
# provisioning over SSH cannot answer it. cloud-init turns this into
# /etc/sudoers.d/90-cloud-init-users.
$rule = "  sudo: 'ALL=(ALL) NOPASSWD:ALL'"
if ($ud2 -notmatch '(?m)^  sudo: .*NOPASSWD') {
    if ($ud2 -match '(?m)^  sudo:') { $ud2 = $ud2 -replace '(?m)^  sudo:.*?(?=\r?$)', $rule }
    else { $ud2 = $ud2 -replace '(?m)^(user:\r?\n  name: .*?)(?=\r?$)', ('$1' + $nl + $rule) }
    if ($ud2 -notmatch '(?m)^  sudo: .*NOPASSWD') { throw 'could not set sudo in user-data (no user: entry with a name)' }
    'user-data: passwordless sudo for the user'
}
[IO.File]::WriteAllText($p + 'user-data', $ud2, $enc)

# Parse both, in WSL, from temporary copies that are deleted straight after.
$tmp = Join-Path $env:TEMP ("prep-card-check-" + [guid]::NewGuid())
New-Item -ItemType Directory $tmp | Out-Null
try {
    Copy-Item -LiteralPath ($p + 'user-data') -Destination (Join-Path $tmp 'user-data')
    Copy-Item -LiteralPath ($p + 'network-config') -Destination (Join-Path $tmp 'network-config')
    $wtmp = '/mnt/' + $tmp.Substring(0, 1).ToLower() + ($tmp.Substring(2) -replace '\\', '/')
    # Check what the edits above are for, as cloud-init will read it; print no values.
    $py = @'
import yaml, sys
d = sys.argv[1]
for f in ('user-data', 'network-config'):
    y = yaml.safe_load(open(d + '/' + f))
    print(f, 'parses')
ud = yaml.safe_load(open(d + '/user-data'))
u = ud.get('user') or {}
assert u.get('name') and u.get('ssh_authorized_keys'), 'no user with an SSH key'
assert 'NOPASSWD' in str(u.get('sudo')), 'sudo is not passwordless'
assert (ud.get('growpart') or {}).get('mode') == 'off' and ud.get('resize_rootfs') is False, 'root would grow'
print('user-data: user, SSH key, passwordless sudo, no root growth')
'@
    $py | Set-Content -Encoding ascii (Join-Path $tmp 'check.py')
    $out = wsl.exe -d Debian -u root -- python3 "$wtmp/check.py" $wtmp 2>&1
    ($out | Out-String) -replace "`0", ''
    if ($LASTEXITCODE -ne 0) { throw 'a first-boot file does not parse; the card would come up with no user' }
}
finally {
    Remove-Item -Recurse -Force $tmp
}

if ($vols) { $vols[0] | Write-VolumeCache }
"ready; originals in $bk"
