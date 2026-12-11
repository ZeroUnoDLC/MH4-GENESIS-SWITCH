# MH4 Genesis: the player's build tool (Windows PowerShell 5.1 or PowerShell 7). Needs only Docker Desktop.
#   .\mh4g-build.ps1 -Base <base game .3ds/.cci/.cxi> -Update <update .cia> [-Out <folder>] [options]
# Builds, on this machine, from YOUR OWN decrypted copy of Monster Hunter 4 Ultimate EUR v1.1.0, the folder out\sd to copy
# to the root of the Switch's SD card. Nothing of the game is distributed or leaves this machine. See README.md here.
#   -AllowUnknownRomfs  continue when a RomFS hash is not the known one (UNTESTED)
#   -Jobs N             compiler jobs (default: by the CPUs and the memory Docker sees)
#   -RebuildImage       build the Docker image again
#   -Clean              delete the tool's Docker volumes (mh4g-build-*) and the image, after showing them
#
#   .\mh4g-build.ps1 hdpack -Pack <folder of an Azahar/Citra texture pack> [-Out <folder>] [-Name <name>] [-ExcludeDir <folder name>, ...]
#   Converts your own texture pack, once, on this PC, into the single .hdpk archive the console reads (BC7 with mips; half
#   scale, 2048 longest side). It writes <out>\sd\switch\mh4g\native\hdpack\<name>.hdpk. The pack is read-only. See README.md.
param(
    [Parameter(Position = 0)][string]$Command = 'build',
    [string]$Pack, [string]$Name, [string[]]$ExcludeDir = @(),
    [string]$Base, [string]$Update, [string]$Out = (Join-Path (Get-Location) 'out'),
    [switch]$AllowUnknownRomfs, [int]$Jobs = 0, [switch]$RebuildImage, [switch]$Clean
)
$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$repo = (Resolve-Path (Join-Path $here '..\..')).Path
$image = 'mh4g-build:s7-09'
$volumes = 'mh4g-build-work', 'mh4g-build-nxvk', 'mh4g-build-src', 'mh4g-build-gen', 'mh4g-build-code'

function Die($en, $es) { [Console]::Error.WriteLine("error: $en"); [Console]::Error.WriteLine("error (es): $es"); exit 2 }
function Dk { & docker @args; if ($LASTEXITCODE -ne 0) { throw "docker $($args[0]) failed (exit $LASTEXITCODE)" } }

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) { Die 'Docker is not installed or not on the PATH.' 'Docker no esta instalado.' }
docker info *> $null
if ($LASTEXITCODE -ne 0) { Die 'Docker is not running: start Docker Desktop and try again.' 'Docker no esta en marcha.' }

if ($Clean) {
    Write-Host 'This deletes the Docker volumes and image of this tool (the generated C, the build caches, the image):'
    $volumes | ForEach-Object { Write-Host "  volume $_" }; Write-Host "  image  $image"
    if ((Read-Host 'Delete them? [y/N]') -ne 'y') { Write-Host 'nothing deleted'; exit 0 }
    foreach ($v in $volumes) { docker volume rm $v 2>$null | Out-Null }
    docker image rm $image 2>$null | Out-Null
    exit 0
}

if ($Command -ne 'build' -and $Command -ne 'hdpack') { Die "unknown command '$Command' (build or hdpack)." "comando desconocido '$Command' (build o hdpack)." }
if ($Command -eq 'hdpack') {
    if (-not $Pack) { Die 'give -Pack.' 'falta -Pack.' }
    if (-not (Test-Path -LiteralPath $Pack -PathType Container)) { Die "the texture pack must be a folder that exists: $Pack" "el paquete tiene que ser una carpeta que exista: $Pack" }
    $Pack = (Resolve-Path -LiteralPath $Pack).Path
} else {
    if (-not $Base -or -not $Update) { Die 'give -Base and -Update.' 'faltan -Base y -Update.' }
    if (-not (Test-Path -LiteralPath $Base)) { Die "the base file does not exist: $Base" "no existe el archivo base: $Base" }
    if (-not (Test-Path -LiteralPath $Update)) { Die "the update file does not exist: $Update" "no existe la actualizacion: $Update" }
    $Base = (Resolve-Path -LiteralPath $Base).Path; $Update = (Resolve-Path -LiteralPath $Update).Path
}
$Out = [System.IO.Path]::GetFullPath($(if ([System.IO.Path]::IsPathRooted($Out)) { $Out } else { Join-Path (Get-Location) $Out }))

# the output must not be inside this checkout: nothing made from the game may land in Git
$o = ($Out.TrimEnd('\') + '\').ToLowerInvariant(); $r = ($repo.TrimEnd('\') + '\').ToLowerInvariant()
if ($o.StartsWith($r)) {
    Die "the output folder $Out is inside the repository checkout $repo: choose a folder outside it." "la carpeta de salida $Out esta dentro del repositorio: elige una fuera de él."
}

New-Item -ItemType Directory -Force -Path $Out | Out-Null
docker image inspect $image *> $null
if ($RebuildImage -or $LASTEXITCODE -ne 0) {
    Write-Host "== building the Docker image $image (first time: ~10 GB of downloads, several minutes)"
    Dk build -t $image -f (Join-Path $here 'Dockerfile') (Join-Path $here 'container')
}
foreach ($v in $volumes) { docker volume create $v | Out-Null }

$common = @('-v', "$repo\tools:/tools:ro", '-v', "$repo\runtime:/runtime:ro")
$pipeline = 'bash', '/tools/mh4g-build/container/pipeline.sh'
if ($Command -eq 'hdpack') {
    Write-Host '== the runtime tree (needs the network the first time)'
    Dk run --rm @common -v mh4g-build-src:/src $image bash /tools/mh4g-build/container/pipeline.sh fetch-tree
    $exfile = ($ExcludeDir | ForEach-Object { "$_`n" }) -join ''
    $extra = @()
    if ($Name) { $extra += @('-e', "PACK_NAME=$Name") }
    if ($Jobs -gt 0) { $extra += @('-e', "JOBS=$Jobs") }
    Write-Host '== the texture pack'
    Dk run --rm @common -v mh4g-build-work:/work -v mh4g-build-src:/src -v "${Pack}:/in/pack:ro" -v "${Out}:/out" `
        -e "HOST_OUT=$Out" -e "HOST_REPO=$repo" -e "EXCLUDE_DIRS=$exfile" @extra $image bash /tools/mh4g-build/container/pipeline.sh hdpack
    Write-Host "Done. Copy the CONTENT of $Out\sd to the root of the SD card."
    exit 0
}
Write-Host '== sources (needs the network the first time)'
Dk run --rm @common -v mh4g-build-nxvk:/work -v mh4g-build-src:/src $image @pipeline fetch
Write-Host '== NXVK, the Vulkan driver (first time: several minutes)'
Dk run --rm @common -v mh4g-build-nxvk:/work $image @pipeline nxvk
Write-Host '== the build'
$extra = @()
if ($Jobs -gt 0) { $extra += @('-e', "JOBS=$Jobs") }
Dk run --rm @common `
    -v mh4g-build-work:/work -v mh4g-build-src:/src -v mh4g-build-nxvk:/nxvk:ro -v mh4g-build-gen:/g04 -v mh4g-build-code:/code `
    -v "$(Split-Path -Parent $Base):/in/base-dir:ro" -v "$(Split-Path -Parent $Update):/in/update-dir:ro" -v "${Out}:/out" `
    -e "BASE_NAME=$(Split-Path -Leaf $Base)" -e "UPDATE_NAME=$(Split-Path -Leaf $Update)" `
    -e "ALLOW_UNKNOWN_ROMFS=$([int]$AllowUnknownRomfs.IsPresent)" -e "HOST_OUT=$Out" -e "HOST_REPO=$repo" @extra `
    $image @pipeline main
Write-Host "Done. Copy the CONTENT of $Out\sd to the root of the SD card."
