# Compares all v2 tools against fewer tools on the local 8B model. Uses no API tokens.
# Usage (from the project folder):  .\bench\bugfix\run_toolsets.ps1 -Trials 3
param([int]$Trials = 3)

$task = (Get-Content bench\bugfix\prompt.txt -Raw).Trim()
$variants = [ordered]@{
    "all"   = @()
    "fewer" = @("--drop", "search,write_file")
}

foreach ($trial in 1..$Trials) {
    foreach ($name in $variants.Keys) {
        $label = "tools-$name-llama8b-t$trial"
        Write-Host "`n===== $label =====" -ForegroundColor Cyan
        python bench\bugfix\prepare.py $label
        if ($LASTEXITCODE -ne 0) { continue }
        $extra = $variants[$name]
        harness agent $task --model llama3.1:8b @extra --workspace "C:\dev\runs\$label"
        python bench\bugfix\check.py "C:\dev\runs\$label"
    }
}
