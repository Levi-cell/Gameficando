param([string]$PgBin, [switch]$Stop)
$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)
if (-not $PgBin) {
    $PgBin = Split-Path (Get-Command pg_ctl.exe -ErrorAction Stop).Source
}
$server = Join-Path $env:LOCALAPPDATA 'AdenLibrary'
$data = Join-Path $server 'postgres'
$pg = Join-Path $PgBin 'pg_ctl.exe'
if ($Stop) {
    & $pg -D $data -m fast -w stop
    exit $LASTEXITCODE
}
if (-not (Test-Path -LiteralPath "$data\PG_VERSION")) {
    if (Test-Path -LiteralPath .env) {throw 'An .env already exists. Keep your settings and configure PostgreSQL manually.'}
    [void][IO.Directory]::CreateDirectory($server)
    $pw = [Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(32))
    $key = [Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(50))
    $pwfile = Join-Path $server 'init.pw'
    try {
        Set-Content -LiteralPath $pwfile -Value $pw -Encoding ascii
        & (Join-Path $PgBin 'initdb.exe') -D $data -U aden_local --encoding=UTF8 --locale=C --auth=scram-sha-256 --pwfile=$pwfile
        if ($LASTEXITCODE) {throw 'initdb failed'}
    } finally {
        Remove-Item -LiteralPath $pwfile -ErrorAction SilentlyContinue
    }
    Set-Content -LiteralPath .env -Encoding ascii -Value @(
        "DJANGO_SECRET_KEY=$key", "DJANGO_DEBUG=true", "DB_NAME=aden_library", "DB_USER=aden_local",
        "DB_HOST=127.0.0.1", "DB_PORT=55439", "DB_PASSWORD=$pw", "DB_SSLMODE=disable",
        "GOOGLE_CLIENT_ID=", "GOOGLE_CLIENT_SECRET="
    )
}
& $pg -D $data status | Out-Null
if ($LASTEXITCODE) {
    & $pg -D $data -l "$server\postgres.log" -o "-h 127.0.0.1 -p 55439" -w start
    if ($LASTEXITCODE) {throw 'pg_ctl failed'}
}
$setup = @"
from dotenv import dotenv_values
import psycopg
cfg = dotenv_values('.env')
if (cfg['DB_HOST'], cfg['DB_PORT'], cfg['DB_USER'], cfg['DB_NAME']) != ('127.0.0.1','55439','aden_local','aden_library'):
    raise SystemExit('Expected local Aden settings')
with psycopg.connect(host='127.0.0.1',port=55439,dbname='postgres',user='aden_local',password=cfg['DB_PASSWORD'],autocommit=True) as c:
    if not c.execute("select 1 from pg_database where datname='aden_library'").fetchone():
        c.execute("create database aden_library")
    print('Local PostgreSQL is ready')
"@
& .\.venv\Scripts\python.exe -c $setup
exit $LASTEXITCODE
