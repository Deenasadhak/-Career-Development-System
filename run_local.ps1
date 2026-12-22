param([switch]$Reminders, [switch]$Check)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$python = Join-Path $PSScriptRoot '.venv/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $python)) { throw 'Create .venv and install requirements.txt first. See README.md.' }
function Invoke-PathwaysCommand {
    & $python manage.py @args
    if ($LASTEXITCODE -ne 0) { throw 'Django command failed. See output above.' }
}
$state = Join-Path $PSScriptRoot 'local-state'
New-Item -ItemType Directory -Force -Path $state | Out-Null
$key = Join-Path $state 'local.key'
if (-not (Test-Path -LiteralPath $key)) {
    & $python -c 'import secrets; print(secrets.token_urlsafe(64))' | Set-Content -Encoding ascii -LiteralPath $key
}
$env:SECRET_KEY = (Get-Content -Raw -LiteralPath $key).Trim()
$env:DEBUG = 'true'
$env:ALLOWED_HOSTS = 'localhost,127.0.0.1'
$env:SITE_URL = 'http://127.0.0.1:8981'
$env:DATABASE_PATH = Join-Path $state 'preview.sqlite3'
$env:STATIC_ROOT = Join-Path $state 'assets'
$env:EMAIL_FILE_PATH = Join-Path $state 'outbox'
$env:EMAIL_HOST = ''
$env:LOCAL_PREVIEW = 'true'
$env:SHARED_CACHE = 'true'
$env:REVIEWED_ONLY = 'true'
$env:VAPID_PRIVATE_KEY = Join-Path $state 'local.pem'
$env:VAPID_PUBLIC_KEY = & $python vapid_key.py $env:VAPID_PRIVATE_KEY
$env:VAPID_CONTACT = 'mailto:dev@example.org'
if ($Reminders) {
    if (-not (Test-Path -LiteralPath $env:DATABASE_PATH)) { throw 'Launch the preview first.' }
    Invoke-PathwaysCommand send_reminders --watch
    exit
}
$fresh = -not (Test-Path -LiteralPath $env:DATABASE_PATH)
if (-not $fresh) {
    $stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
    Invoke-PathwaysCommand backup_sqlite (Join-Path $state "backup-$stamp.sqlite3")
}
Invoke-PathwaysCommand migrate --noinput
Invoke-PathwaysCommand createcachetable
if ($fresh) { Invoke-PathwaysCommand loaddata catalogue questions }
Invoke-PathwaysCommand import_programmes
Invoke-PathwaysCommand collectstatic --noinput
if ($Check) {
    $env:DEBUG='false'
    $env:HSTS_SUBDOMAINS='true'
    $env:HSTS_PRELOAD='true'
    Invoke-PathwaysCommand check --deploy --fail-level WARNING
    Invoke-PathwaysCommand readiness --local
    exit
}
& $python -m waitress --listen=127.0.0.1:8981 --threads=6 Carrier_Counsil.wsgi:application
