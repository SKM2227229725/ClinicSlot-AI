# One-time backend setup. Run from the ClinicSlotAI folder:   .\scripts\setup.ps1
$ErrorActionPreference = "Stop"
Set-Location "$PSScriptRoot\..\backend"

if (-not (Test-Path ".venv")) { python -m venv .venv }
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    # generate a random key the Kipps API Functions must send to this backend
    $key = -join ((48..57) + (97..122) | Get-Random -Count 40 | ForEach-Object { [char]$_ })
    (Get-Content ".env") -replace "^AGENT_API_KEY=.*", "AGENT_API_KEY=$key" | Set-Content ".env"
    Write-Host "Created backend\.env with a fresh AGENT_API_KEY. Now edit DB_PASSWORD and the Kipps values."
}

Write-Host "`nNext (in backend\, venv active):"
Write-Host "  .\.venv\Scripts\Activate.ps1"
Write-Host "  python manage.py migrate"
Write-Host "  python manage.py createsuperuser"
Write-Host "  python manage.py seed_demo --receptionist 91XXXXXXXXXX"
Write-Host "  python manage.py runserver"
Write-Host "Then, in a second terminal: python manage.py run_scheduler"
Write-Host "Then test the whole flow without WhatsApp: python ..\scripts\simulate_agent.py --key <AGENT_API_KEY from .env>"
