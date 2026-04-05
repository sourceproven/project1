$ErrorActionPreference = "SilentlyContinue"

$Roots = @(
  "D:\project3",
  "D:\Project2",
  "D:\creator-ai",
  "D:\AI",
  "D:\config"
) | Where-Object { Test-Path $_ }

$OutDir = Join-Path $PSScriptRoot "..\.secrets"
$OutFile = Join-Path $OutDir "extracted_keys.txt"
$LogFile = Join-Path $OutDir "extract_keys.log"

New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
Set-Content -Path $OutFile -Value @(
  "# Extracted key candidates"
  "# Generated: $(Get-Date -Format s)"
  ""
) -Encoding UTF8
Set-Content -Path $LogFile -Value "Started $(Get-Date -Format s)" -Encoding UTF8

$Patterns = @(
  "OPENAI_API_KEY\s*[=:]\s*.+",
  "CLAUDE_API_KEY\s*[=:]\s*.+",
  "ANTHROPIC_API_KEY\s*[=:]\s*.+",
  "[A-Z0-9_]*(API_KEY|ACCESS_TOKEN|SECRET_KEY|AUTH_TOKEN|BEARER_TOKEN|PASSWORD)\s*[=:]\s*.+",
  "sk-proj-[A-Za-z0-9_-]+",
  "sk-ant-[A-Za-z0-9_-]+",
  "AIza[0-9A-Za-z\-_]+",
  "ghp_[A-Za-z0-9]+",
  "github_pat_[A-Za-z0-9_]+",
  "hf_[A-Za-z0-9]+"
)

$AllowedExts = @(".env", ".local", ".ini", ".toml", ".yaml", ".yml", ".json", ".txt", ".md", ".ps1", ".py", ".cfg")
$SkipRegex = "\\.git\\|node_modules|\\.venv|site-packages|__pycache__|dist|build|\\.run\\|\\.secrets\\"
$seen = New-Object 'System.Collections.Generic.HashSet[string]'

foreach ($Root in $Roots) {
  Add-Content -Path $LogFile -Value "Scanning $Root"
  $Files = Get-ChildItem $Root -Recurse -File -ErrorAction SilentlyContinue | Where-Object {
    $_.FullName -notmatch $SkipRegex -and ($AllowedExts -contains $_.Extension -or $_.Name -like "*.env")
  }

  foreach ($File in $Files) {
    foreach ($Pattern in $Patterns) {
      $Matches = Select-String -Path $File.FullName -Pattern $Pattern -CaseSensitive:$false -ErrorAction SilentlyContinue
      foreach ($Match in $Matches) {
        $Key = "{0}:{1}:{2}" -f $Match.Path, $Match.LineNumber, $Match.Line.Trim()
        if ($seen.Add($Key)) {
          Add-Content -Path $OutFile -Value @(
            "FILE: $($Match.Path)"
            "LINE: $($Match.LineNumber)"
            "MATCH: $($Match.Line.Trim())"
            ""
          )
        }
      }
    }
  }
}

$Count = (Select-String -Path $OutFile -Pattern "^FILE:" | Measure-Object).Count
Add-Content -Path $LogFile -Value "Done $(Get-Date -Format s) count=$Count"
Write-Output "WROTE: $OutFile"
Write-Output "COUNT: $Count"
