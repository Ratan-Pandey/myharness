# Runs the bug-fix task on every model with one toolset.
# Usage (from the project folder):  .\bench\bugfix\run_all.ps1 -Tools basic -Trial 2
param(
    [ValidateSet("basic", "v2")][string]$Tools = "v2",
    [int]$Trial = 1
)

$task = (Get-Content bench\bugfix\prompt.txt -Raw).Trim()
$groq = @("--base-url", "https://api.groq.com/openai/v1", "--key-env", "GROQ_API_KEY")
$models = [ordered]@{
    "gptoss20b"  = "openai/gpt-oss-20b"
    "gptoss120b" = "openai/gpt-oss-120b"
    "qwen27b"    = "qwen/qwen3.8-27b"
    "llama8b"    = "llama3.1:8b"
}

foreach ($name in $models.Keys) {
    $label = "bugfix-$Tools-$name-t$Trial"
    Write-Host "`n===== $label =====" -ForegroundColor Cyan
    python bench\bugfix\prepare.py $label
    if ($LASTEXITCODE -ne 0) { continue }
    $extra = @()
    if ($name -ne "llama8b") { $extra = $groq }
    harness agent $task --model $models[$name] @extra --workspace "C:\dev\runs\$label" --tools $Tools
    python bench\bugfix\check.py "C:\dev\runs\$label"
}