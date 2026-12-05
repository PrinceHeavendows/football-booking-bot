[CmdletBinding()]
param(
    [switch]$Install,
    [switch]$Uninstall,
    [switch]$Preview,
    [switch]$Once,
    [int]$PollSeconds = 15,
    [int]$QuietSeconds = 30
)

$ErrorActionPreference = 'Stop'
if (Get-Variable -Name PSNativeCommandUseErrorActionPreference -ErrorAction SilentlyContinue) {
    $PSNativeCommandUseErrorActionPreference = $false
}

$TaskName = 'FootballBookingBotGitHubSync'
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$GitDirValue = (& git -C $RepoRoot rev-parse --git-dir)
if ($LASTEXITCODE -ne 0) { throw 'This folder is not a Git repository.' }
$GitDir = if ([IO.Path]::IsPathRooted($GitDirValue)) { $GitDirValue } else { Join-Path $RepoRoot $GitDirValue }
$LogPath = Join-Path $GitDir 'auto-sync.log'
$AllowedRoots = @('.agents', '.github', 'chatgpt', 'config', 'docs', 'scripts', 'src', 'tests')
$AllowedRootFiles = @('.gitignore', 'LICENSE', 'README.md', 'pyproject.toml')
$AllowedGeneratedFiles = @('outputs/slips.json', 'outputs/slips-2026-12-05-riskier.json', 'work/todays-feed.json', 'work/todays-feed.template.json', 'work/second-slip-feed.json')
$AllowedExtensions = @('.md', '.json', '.py', '.ps1', '.toml', '.yaml', '.yml', '.zip', '.gitignore')
$SecretPattern = '(?i)(gh[pousr]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-(?:proj-)?[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16}|AIza[A-Za-z0-9_-]{35}|\b\d{8,12}:[A-Za-z0-9_-]{30,}\b|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|(?:api[_-]?key|access[_-]?token|client[_-]?secret)\s*[:=]\s*["'']?[A-Za-z0-9/_+=.-]{16,})'

function Write-Log([string]$Message) {
    $stamp = [DateTimeOffset]::Now.ToString('yyyy-MM-dd HH:mm:ss zzz')
    Add-Content -LiteralPath $LogPath -Value "$stamp $Message" -Encoding UTF8
}

function Invoke-Git([string[]]$Arguments, [switch]$AllowFailure) {
    $savedPreference = $ErrorActionPreference
    try {
        # Windows PowerShell 5.1 turns Git's routine stderr progress into
        # ErrorRecords; collect it without aborting a successful command.
        $ErrorActionPreference = 'Continue'
        $result = & git -C $RepoRoot @Arguments 2>&1
        $exitCode = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $savedPreference
    }
    if ($exitCode -ne 0 -and -not $AllowFailure) {
        throw "git $($Arguments -join ' ') failed ($exitCode): $($result -join ' ')"
    }
    return $result
}

function Convert-ToRepoPath([string]$Path) {
    $normalized = $Path.Replace('\', '/')
    if ($normalized.StartsWith('./')) { $normalized = $normalized.Substring(2) }
    return $normalized
}

function Test-AllowedPath([string]$Path) {
    $relative = Convert-ToRepoPath $Path
    if ($relative -in $AllowedRootFiles -or $relative -in $AllowedGeneratedFiles) { return $true }
    if ($relative -notmatch '^(' + (($AllowedRoots | ForEach-Object { [regex]::Escape($_) }) -join '|') + ')/') { return $false }
    if ($relative -match '(?i)(^|/)\.env(?:$|\.)|(^|/)[^/]*(?:secret|credential|private[-_]?key|access[-_]?token)[^/]*(?:/|$)|\.(?:sqlite3?|db|pem|key|p12|pfx|log|bak|tmp)$') { return $false }
    if ($relative -match '^(work|outputs)/' -and $relative -notin $AllowedGeneratedFiles -and $relative -notin @('work/todays-feed.template.json', 'outputs/.gitkeep', 'work/.gitkeep')) { return $false }
    return [IO.Path]::GetExtension($relative).ToLowerInvariant() -in $AllowedExtensions -or $relative -in @('outputs/.gitkeep', 'work/.gitkeep')
}

function Get-ApprovedPaths {
    $paths = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    foreach ($path in (Invoke-Git @('ls-files'))) {
        $relative = [string]$path
        if ($relative -and (Test-AllowedPath $relative)) { [void]$paths.Add((Convert-ToRepoPath $relative)) }
    }
    foreach ($root in $AllowedRoots) {
        $folder = Join-Path $RepoRoot $root
        if (-not (Test-Path -LiteralPath $folder -PathType Container)) { continue }
        foreach ($file in (Get-ChildItem -LiteralPath $folder -File -Recurse -Force -ErrorAction SilentlyContinue)) {
            $relative = $file.FullName.Substring($RepoRoot.TrimEnd('\').Length).TrimStart('\', '/')
            if (Test-AllowedPath $relative) { [void]$paths.Add((Convert-ToRepoPath $relative)) }
        }
    }
    foreach ($path in $AllowedRootFiles + $AllowedGeneratedFiles) {
        if (Test-Path -LiteralPath (Join-Path $RepoRoot $path) -PathType Leaf) { [void]$paths.Add($path) }
    }
    return @($paths | Sort-Object)
}

function Get-ActivitySignature([string[]]$Paths) {
    $parts = foreach ($relative in $Paths) {
        $absolute = Join-Path $RepoRoot $relative
        if (Test-Path -LiteralPath $absolute -PathType Leaf) {
            $item = Get-Item -LiteralPath $absolute
            $hash = (Get-FileHash -LiteralPath $absolute -Algorithm SHA256).Hash
            "$relative|$($item.Length)|$($item.LastWriteTimeUtc.Ticks)|$hash"
        } else {
            "$relative|DELETED"
        }
    }
    return [string]::Join("`n", $parts)
}

function Test-FileForSecret([string]$RelativePath) {
    $absolute = Join-Path $RepoRoot $RelativePath
    if (-not (Test-Path -LiteralPath $absolute -PathType Leaf)) { return $false }
    if ([IO.Path]::GetExtension($RelativePath).ToLowerInvariant() -eq '.zip') {
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        $archive = [IO.Compression.ZipFile]::OpenRead($absolute)
        try {
            foreach ($entry in $archive.Entries) {
                if ([IO.Path]::GetExtension($entry.FullName).ToLowerInvariant() -notin @('.md', '.json', '.py', '.txt', '.yaml', '.yml', '.toml')) { continue }
                $reader = [IO.StreamReader]::new($entry.Open())
                try { if ([regex]::IsMatch($reader.ReadToEnd(), $SecretPattern)) { return $true } }
                finally { $reader.Dispose() }
            }
        } finally { $archive.Dispose() }
        return $false
    }
    $text = Get-Content -LiteralPath $absolute -Raw -Encoding UTF8
    return [regex]::IsMatch($text, $SecretPattern)
}

function Get-DirtyApprovedPaths([string[]]$Paths) {
    if ($Paths.Count -eq 0) { return @() }
    $status = Invoke-Git (@('status', '--porcelain=v1', '--untracked-files=all', '--ignored=matching', '--') + $Paths)
    return @($status | Where-Object { [string]$_ -match '^\s*[ MADRCU?!]{1,2}\s' })
}

function Push-LocalCommits {
    $currentBranch = ((Invoke-Git @('branch', '--show-current')) -join '').Trim()
    if ($currentBranch -ne 'main') {
        Write-Log "Push paused: current branch is '$currentBranch', expected main."
        return
    }
    Invoke-Git @('fetch', 'origin', 'main') | Out-Null
    $dirty = Invoke-Git @('status', '--porcelain', '--untracked-files=all')
    if ($dirty.Count -gt 0) {
        Write-Log 'Push paused: the working tree has other local changes; no unrelated files were committed.'
        return
    }
    $isAncestor = Invoke-Git @('merge-base', '--is-ancestor', 'origin/main', 'HEAD') -AllowFailure
    if ($LASTEXITCODE -ne 0) {
        try { Invoke-Git @('rebase', 'origin/main') | Out-Null }
        catch {
            Invoke-Git @('rebase', '--abort') -AllowFailure | Out-Null
            Write-Log "Push paused after a remote conflict: $($_.Exception.Message)"
            return
        }
    }
    $ahead = ((Invoke-Git @('rev-list', '--count', 'origin/main..HEAD')) -join '').Trim()
    if ($ahead -eq '0') { return }
    try {
        Invoke-Git @('push', 'origin', 'main') | Out-Null
        Write-Log "Published $ahead local commit(s) to origin/main."
    } catch {
        Write-Log "Push failed; it will retry automatically: $($_.Exception.Message)"
    }
}

function Sync-ApprovedChanges([string[]]$Paths) {
    $branch = ((Invoke-Git @('branch', '--show-current')) -join '').Trim()
    if ($branch -ne 'main') {
        Write-Log "Sync paused: current branch is '$branch', expected main."
        return
    }
    $indexStatus = Invoke-Git @('diff', '--cached', '--name-only')
    if ($indexStatus.Count -gt 0) {
        Write-Log 'Sync paused: the Git staging area already contains changes. Commit or unstage them first.'
        return
    }
    foreach ($relative in $Paths) {
        if (Test-FileForSecret $relative) {
            Write-Log "Sync blocked: secret-like content detected in '$relative'; review it and remove credentials before publishing."
            return
        }
    }
    Invoke-Git @('fetch', 'origin', 'main') | Out-Null
    Invoke-Git (@('add', '--all', '--force', '--') + $Paths) | Out-Null
    $staged = @(Invoke-Git @('diff', '--cached', '--name-only'))
    if ($staged.Count -eq 0) { return }
    $unexpected = @($staged | Where-Object { -not (Test-AllowedPath ([string]$_)) })
    if ($unexpected.Count -gt 0) {
        Invoke-Git @('reset', '--') | Out-Null
        Write-Log "Sync blocked: unexpected staged paths: $($unexpected -join ', ')."
        return
    }
    try {
        Invoke-Git @('commit', '-m', 'Auto-sync approved project activity') | Out-Null
        Write-Log "Committed $($staged.Count) approved project file(s)."
    } catch {
        Invoke-Git @('reset', '--') -AllowFailure | Out-Null
        Write-Log "Commit failed: $($_.Exception.Message)"
        return
    }
    Push-LocalCommits
}

if ($Install) {
    $userId = [Security.Principal.WindowsIdentity]::GetCurrent().Name
    $hostPath = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
    $scriptPath = Join-Path $PSScriptRoot 'auto_sync.ps1'
    $action = New-ScheduledTaskAction -Execute $hostPath -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$scriptPath`"" -WorkingDirectory $RepoRoot
    $trigger = New-ScheduledTaskTrigger -AtLogOn -User $userId
    $settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew -ExecutionTimeLimit ([TimeSpan]::Zero) -Hidden
    $principal = New-ScheduledTaskPrincipal -UserId $userId -LogonType Interactive -RunLevel Limited
    Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Settings $settings -Principal $principal -Description 'Debounced, allowlisted GitHub sync for the football-booking-bot project.' -Force | Out-Null
    Start-ScheduledTask -TaskName $TaskName
    Write-Output "Installed and started the per-user scheduled task '$TaskName'."
    return
}

if ($Uninstall) {
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue
    Write-Output "Removed the per-user scheduled task '$TaskName'."
    return
}

$paths = Get-ApprovedPaths
if ($Preview) {
    Write-Output 'Approved paths:'
    $paths | ForEach-Object { Write-Output "  $_" }
    $suspicious = @($paths | Where-Object { Test-FileForSecret $_ })
    if ($suspicious.Count -gt 0) {
        Write-Output 'Secret-like content detected:'
        $suspicious | ForEach-Object { Write-Output "  $_" }
    } else {
        Write-Output 'Secret scan: no matching patterns found.'
    }
    $dirty = Get-DirtyApprovedPaths $paths
    Write-Output "Approved paths with pending changes: $($dirty.Count)"
    return
}
if ($Once) {
    $dirty = Get-DirtyApprovedPaths $paths
    if ($dirty.Count -gt 0) { Sync-ApprovedChanges $paths }
    Push-LocalCommits
    return
}

$lastSignature = $null
$lastActivity = [DateTimeOffset]::UtcNow
$lastSyncAttempt = [DateTimeOffset]::MinValue
$lastPushAttempt = [DateTimeOffset]::MinValue
Write-Log 'Auto-sync watcher started.'
while ($true) {
    try {
        $paths = Get-ApprovedPaths
        $signature = Get-ActivitySignature $paths
        if ($signature -ne $lastSignature) {
            $lastSignature = $signature
            $lastActivity = [DateTimeOffset]::UtcNow
        }
        $dirty = Get-DirtyApprovedPaths $paths
        if ($dirty.Count -gt 0 -and ([DateTimeOffset]::UtcNow - $lastActivity).TotalSeconds -ge $QuietSeconds -and ([DateTimeOffset]::UtcNow - $lastSyncAttempt).TotalSeconds -ge 60) {
            Sync-ApprovedChanges $paths
            $lastSyncAttempt = [DateTimeOffset]::UtcNow
            $lastPushAttempt = [DateTimeOffset]::UtcNow
        } elseif ($dirty.Count -eq 0 -and ([DateTimeOffset]::UtcNow - $lastPushAttempt).TotalSeconds -ge 60) {
            Push-LocalCommits
            $lastPushAttempt = [DateTimeOffset]::UtcNow
        }
    } catch {
        Write-Log "Watcher error: $($_.Exception.Message)"
    }
    Start-Sleep -Seconds ([Math]::Max(5, $PollSeconds))
}
