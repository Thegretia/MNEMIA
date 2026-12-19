# Demo locale du stockage prive MNEMIA, sans Docker ni PostgreSQL (base SQLite).
# Usage depuis la racine du depot :
#   powershell -ExecutionPolicy Bypass -File scripts\demo-locale.ps1
# Options :
#   -Reinitialiser   repart d'une base et d'un stockage vides
#   -SansServeur     prepare les donnees sans lancer l'API
# Developpement uniquement : la vraie base du projet reste PostgreSQL.

param([switch]$Reinitialiser, [switch]$SansServeur)

# Les commandes Python ecrivent des informations sur stderr : on se fie a $LASTEXITCODE.
$ErrorActionPreference = "Continue"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONIOENCODING = "utf-8"

$racine = Split-Path -Parent $PSScriptRoot
Set-Location $racine
$python = Join-Path $racine "backend\.venv\Scripts\python.exe"

$marqueur = Join-Path $racine "backend\.venv\.mnemia-dependances-ok"
if (-not (Test-Path $python)) {
    Write-Host "Creation de l'environnement Python (quelques minutes la premiere fois)..."
    py -3.12 -m venv backend\.venv
    if ($LASTEXITCODE -ne 0) { throw "Echec de la creation de l'environnement Python (Python 3.12 requis)." }
}
# Installation rejouee tant qu'elle n'a pas reussi une fois (marqueur ecrit a la fin).
if (-not (Test-Path $marqueur)) {
    Write-Host "Installation des dependances Python..."
    & $python -m pip install --upgrade pip
    if ($LASTEXITCODE -ne 0) { throw "Echec de la mise a jour de pip." }
    & $python -m pip install -r backend\requirements-dev.txt
    if ($LASTEXITCODE -ne 0) { throw "Echec de l'installation des dependances : relance le script." }
    New-Item -ItemType File -Force $marqueur | Out-Null
}

$var = Join-Path $racine "backend\var"
New-Item -ItemType Directory -Force $var | Out-Null
$base = Join-Path $var "demo.sqlite3"
$stockage = Join-Path $var "documents-demo"
$fichiers = Join-Path $var "demo-fichiers"
$comptes = Join-Path $var "demo-comptes.txt"
$motDePasseAdmin = Join-Path $var "demo-superadmin.txt"

if ($Reinitialiser) {
    foreach ($cible in @($base, $stockage, $comptes, $motDePasseAdmin)) {
        if (Test-Path $cible) { Remove-Item -Recurse -Force $cible -Confirm:$false }
    }
}

if (-not (Test-Path $motDePasseAdmin)) {
    $aleatoire = -join ((48..57) + (65..90) + (97..122) | Get-Random -Count 20 | ForEach-Object { [char]$_ })
    "Demo-$aleatoire" | Out-File -Encoding ascii -NoNewline $motDePasseAdmin
}

$env:APP_ENV = "development"
$env:DATABASE_URL = "sqlite+pysqlite:///" + ($base -replace '\\', '/')
$env:STORAGE_ROOT = $stockage
$env:SEED_SUPERADMIN_EMAIL = "admin@mnemia.org"
$env:SEED_SUPERADMIN_PASSWORD = (Get-Content $motDePasseAdmin -Raw).Trim()

Write-Host "`n[1/3] Migrations de la base..."
& $python -m alembic -c backend\alembic.ini upgrade head 2>&1 | Out-Null
if ($LASTEXITCODE -ne 0) { throw "Echec des migrations." }

Write-Host "[2/3] Roles et super administrateur..."
& $python -m backend.db.seed
if ($LASTEXITCODE -ne 0) { throw "Echec du seeder." }

Write-Host "[3/3] Comptes, memoires et fichiers de demonstration..."
$sortie = & $python -m backend.db.demo_storage --fichiers $fichiers
if ($LASTEXITCODE -ne 0) { throw "Echec du script de demonstration." }
$resume = @(
    "super_admin  admin@mnemia.org  mot de passe : $($env:SEED_SUPERADMIN_PASSWORD)"
) + $sortie
$resume | Out-File -Encoding utf8 $comptes

Write-Host "`n================ A GARDER POUR LA DEMO ================"
$resume | ForEach-Object { Write-Host $_ }
Write-Host "======================================================="
Write-Host "Ces informations sont aussi dans : $comptes"
Write-Host "Fichiers PDF de demo : $fichiers"

if (-not $SansServeur) {
    Write-Host "`nAPI lancee : ouvre http://127.0.0.1:8000/docs  (Ctrl+C pour arreter)`n"
    & $python -m uvicorn backend.api.main:app --host 127.0.0.1 --port 8000
    if ($LASTEXITCODE -ne 0) {
        Write-Host "L'API s'est arretee avec une erreur (code $LASTEXITCODE). Le port 8000 est-il deja utilise ?"
        exit $LASTEXITCODE
    }
}
