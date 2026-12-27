param(
    [Parameter(Mandatory=$true)][string]$Source,
    [string[]]$Languages = @("fr", "es"),
    [string]$Python = "python",
    [switch]$PrepareOnly,
    [switch]$BuildOnly,
    [switch]$Force
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$tool = Join-Path $root "scripts\mindfu_translate.py"
$argsList = @()

if ($PrepareOnly) {
    $argsList += "prepare"
} elseif ($BuildOnly) {
    $argsList += "build-all"
} else {
    $argsList += "run"
}

$argsList += @("--source", (Resolve-Path $Source).Path, "--root", $root, "--languages")
$argsList += $Languages
if ($Force) { $argsList += "--force" }

& $Python $tool @argsList
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
