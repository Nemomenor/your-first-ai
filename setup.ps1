# ============================================================
#  Your First AI — one-command setup (Windows PowerShell)
#
#  Clones nothing by itself; run it INSIDE the project folder.
#  It will: create .env, ask for your tokens, install deps
#  into a virtual environment, and start the bot.
#
#  Usage:
#    git clone https://github.com/<you>/your-first-ai.git
#    cd your-first-ai
#    .\setup.ps1
#
#  If PowerShell blocks scripts, allow them for your user once:
#    Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
# ============================================================

$ErrorActionPreference = "Stop"

Write-Host ""
Write-Host "=============================================" -ForegroundColor Cyan
Write-Host "   Your First AI  -  one-command setup"      -ForegroundColor Cyan
Write-Host "=============================================" -ForegroundColor Cyan
Write-Host ""

# ---------- 1) .env ----------
if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "[1/4] Created .env from .env.example" -ForegroundColor Green
} else {
    Write-Host "[1/4] .env already exists - keeping it" -ForegroundColor Green
}

# ---------- 2) prompt for required values ----------
function Read-Value([string]$Name, [string]$Hint) {
    $line = Select-String -Path ".env" -Pattern "^$Name=" | Select-Object -First 1
    $current = ""
    if ($line) { $current = $line.Line.Substring($Name.Length + 1) }
    $isFilled = $current -and ($current -notmatch "your_token|your_|change_me|^\s*$")
    if ($isFilled) {
        Write-Host "  $Name : already set" -ForegroundColor DarkGray
        return
    }
    Write-Host ""
    Write-Host "  $Hint" -ForegroundColor Yellow
    $val = Read-Host "  $Name"
    if ($val) {
        $lines = Get-Content ".env"
        $new = @()
        $found = $false
        foreach ($ln in $lines) {
            if ($ln -match "^$Name=") {
                $new += "$Name=$val"
                $found = $true
            } else {
                $new += $ln
            }
        }
        if (-not $found) { $new += "$Name=$val" }
        Set-Content ".env" $new -Encoding UTF8
        Write-Host "  saved" -ForegroundColor Green
    } else {
        Write-Host "  skipped (you can edit .env later)" -ForegroundColor DarkGray
    }
}

Write-Host ""
Write-Host "[2/4] Now I need three values (leave empty to skip and edit .env later):" -ForegroundColor Cyan

Read-Value "BOT_TOKEN"      "BOT_TOKEN - from @BotFather: send /newbot, copy the token"
Read-Value "ADMIN_ID"       "ADMIN_ID  - your Telegram numeric ID (ask @userinfobot)"
Read-Value "GEMINI_API_KEY" "GEMINI_API_KEY - from https://aistudio.google.com/apikey"

# ---------- 3) Python environment + dependencies ----------
Write-Host ""
Write-Host "[3/4] Setting up Python environment..." -ForegroundColor Cyan
if (-not (Test-Path ".venv")) {
    python -m venv .venv
    if ($LASTEXITCODE -ne 0) {
        Write-Host "  ERROR: python not found. Install Python 3.10+ and check 'Add to PATH'." -ForegroundColor Red
        exit 1
    }
}
& ".\.venv\Scripts\python.exe" -m pip install -q --upgrade pip
& ".\.venv\Scripts\python.exe" -m pip install -q -r requirements.txt
Write-Host "  dependencies installed" -ForegroundColor Green

# ---------- 4) sanity check + run ----------
Write-Host ""
Write-Host "[4/4] Starting the bot..." -ForegroundColor Cyan

$tokenLine = Select-String -Path ".env" -Pattern "^BOT_TOKEN=" | Select-Object -First 1
$token = ""
if ($tokenLine) { $token = $tokenLine.Line.Substring(10) }
if (-not $token -or $token -match "your_token|your_|change_me") {
    Write-Host ""
    Write-Host "  BOT_TOKEN is not set yet." -ForegroundColor Red
    Write-Host "  Open .env, fill in BOT_TOKEN (and ADMIN_ID, GEMINI_API_KEY)," -ForegroundColor Yellow
    Write-Host "  then run:  .\start.bat   (or re-run .\setup.ps1)" -ForegroundColor Yellow
    exit 1
}

& ".\.venv\Scripts\python.exe" "bot.py"
