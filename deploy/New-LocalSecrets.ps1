# Generate a fresh local set once. Never print or replace existing credentials.
$ErrorActionPreference = 'Stop'
$directory = Join-Path $PSScriptRoot 'secrets'
$names = @('postgres_password','owner_password','runtime_password','jwt_secret')
$existing = @($names | Where-Object { Test-Path -LiteralPath (Join-Path $directory $_) })
if ($existing.Count -eq $names.Count) {
    Write-Output 'Existing secret files preserved.'
    return
}
if ($existing.Count) { throw 'Partial secret set. Restore the missing files before continuing.' }
New-Item -ItemType Directory -Force -Path $directory | Out-Null
$random = [Security.Cryptography.RandomNumberGenerator]::Create()
try {
    foreach ($name in $names) {
        $bytes = New-Object byte[] 32
        $random.GetBytes($bytes)
        $hex = [BitConverter]::ToString($bytes).Replace('-', '').ToLowerInvariant()
        $stream = [IO.File]::Open((Join-Path $directory $name), [IO.FileMode]::CreateNew)
        try {
            $data = [Text.Encoding]::ASCII.GetBytes($hex)
            $stream.Write($data, 0, $data.Length)
        } finally { $stream.Dispose() }
    }
} finally { $random.Dispose() }
Write-Output 'Generated four private local Compose secrets.'
