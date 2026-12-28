Param(
    [switch]$WithRouter,
    [switch]$McpOnly,
    [switch]$InstallPlugin,
    [switch]$SkipConfig,
    [string]$KicadCli = "",
    [string]$ConfigPath = "",
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"
$RepoDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$SetupScript = Join-Path $RepoDir "scripts\setup_antigravity.py"

function Find-Python310 {
    $candidates = @(
        @{ Cmd = "py"; Args = @("-3") },
        @{ Cmd = "python"; Args = @() },
        @{ Cmd = "python3"; Args = @() }
    )
    foreach ($c in $candidates) {
        $found = Get-Command $c.Cmd -ErrorAction SilentlyContinue
        if (-not $found) { continue }
        # Skip the Microsoft Store alias stub if present.
        if ($found.Source -like "*\WindowsApps\*") { continue }
        try {
            $ver = & $c.Cmd @($c.Args) -c "import sys; print(f'{sys.version_info[0]}.{sys.version_info[1]}'); raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" 2>$null
            if ($LASTEXITCODE -eq 0) {
                return $c
            }
        } catch {
            continue
        }
    }
    throw "Python 3.10+ not found. Install Python from https://www.python.org/downloads/ and re-run install.ps1."
}

$py = Find-Python310
$pyArgs = @()
$pyArgs += $py.Args
$pyArgs += $SetupScript
if ($WithRouter) { $pyArgs += "--with-router" }
if ($McpOnly) { $pyArgs += "--mcp-only" }
if ($InstallPlugin) { $pyArgs += "--install-plugin" }
if ($SkipConfig) { $pyArgs += "--skip-config" }
if ($KicadCli) { $pyArgs += @("--kicad-cli", $KicadCli) }
if ($ConfigPath) { $pyArgs += @("--config-path", $ConfigPath) }
if ($DryRun) { $pyArgs += "--dry-run" }

& $py.Cmd @pyArgs
exit $LASTEXITCODE
