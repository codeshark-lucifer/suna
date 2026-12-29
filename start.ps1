$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot
$python = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (!(Test-Path -LiteralPath $python)) { throw "Follow the setup steps in README.md first." }
if ($env:SUNA_STT -ne "whisper" -and !(Test-Path "models/tinyasr/tinyasr.dll")) {
    Write-Host "Setting up TinyASR for English and Khmer..."
    & $python -m suna.install_asr
    if ($LASTEXITCODE -ne 0) { Write-Warning "TinyASR setup incomplete. Auto mode can use Whisper for English." }
}
$port = if ($env:SUNA_PORT) { [int]$env:SUNA_PORT } else { 11434 }
$endpoint = "http://127.0.0.1:$port/api/tags"
$server = $null
function Test-SunaService {
    try {
        $null = Invoke-RestMethod -Uri $endpoint -TimeoutSec 2
        return $true
    } catch { return $false }
}
try {
    if (!(Test-SunaService)) {
        $previous = $env:OLLAMA_HOST
        try {
            $env:OLLAMA_HOST = "127.0.0.1:$port"
            $server = Start-Process -FilePath "ollama" -ArgumentList "serve" -WindowStyle Hidden -PassThru
        } finally { $env:OLLAMA_HOST = $previous }
        for ($i = 0; $i -lt 10; $i++) {
            if (Test-SunaService) { break }
            Start-Sleep -Milliseconds 500
        }
        if (!(Test-SunaService)) { throw "Ollama did not start. Check ollama serve." }
    }
    & $python -m suna
} finally {
    if ($server -and !$server.HasExited) { $server.Kill() }
}
