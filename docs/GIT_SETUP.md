# Dispatch AI Git setup on Windows

The repository root is `C:\Users\umair\Desktop\FYP\dispatch-ai`. The sibling HTML file belongs to the parent directory and stays outside this repository. Run the stages in the same PowerShell session. Each stage includes a check. Skip completed stages.

## 1 Locate Git and enter the correct directory

```powershell
Set-Location -LiteralPath 'C:\Users\umair\Desktop\FYP'
$git = 'C:\Program Files\Git\cmd\git.exe'
& $git --version
Get-Location
Get-ChildItem -Force
if (!(Test-Path -LiteralPath '.\dispatch-ai')) {
    New-Item -ItemType Directory -Path '.\dispatch-ai'
}
Set-Location -LiteralPath '.\dispatch-ai'
Get-Location
```

The full executable path works even when the current terminal has no Git entry on PATH. On this machine the version check returned Git 2.56.1.windows.2.

## 2 Initialize once

Git init creates local history metadata under .git. It does not upload files or create a GitHub repository. The following guard prevents initializing inside another working tree.

```powershell
if (!(Test-Path -LiteralPath '.git')) {
    & $git rev-parse --show-toplevel 2>$null
    if ($LASTEXITCODE -eq 0) { throw 'A parent repository already exists. Stop here.' }
    & $git init -b main
    if ($LASTEXITCODE -ne 0) { throw 'Git init failed' }
}
& $git rev-parse --show-toplevel
& $git branch --show-current
& $git status --short --branch
```

The root must end in /FYP/dispatch-ai and the branch should be main.

## 3 Verify the five folders and ignore rules

```powershell
foreach ($folder in 'frontend-web','mobile-app','backend','ai-engine','docs') {
    if (!(Test-Path -LiteralPath $folder)) { New-Item -ItemType Directory -Path $folder }
    if (Test-Path -LiteralPath "$folder\.git") { throw "Nested repository in $folder" }
}
Get-ChildItem -Directory -Name
& $git check-ignore -v -- backend/.venv/pyvenv.cfg frontend-web/node_modules/example backend/.env frontend-web/.env.local frontend-web/dist/index.html backend/uploads/private.jpg .vscode/settings.json
& $git status --short --untracked-files=all
```

Git tracks files. The planned folders each contain a short README so they survive a clone. Ignore rules do not remove already tracked files or redact secrets embedded in ordinary source. Never force-add sensitive data.

## 4 Set the local author

A commit records a name and email that can become public. Use your GitHub no-reply email from GitHub settings if you want email privacy. This is separate from signing in to GitHub. Skip configuration if the existing author is correct.

```powershell
$author = Read-Host 'Commit author name'
$email = Read-Host 'Commit email or GitHub no-reply address'
if ([string]::IsNullOrWhiteSpace($author) -or $email -notmatch '^[^@\s]+@[^@\s]+$') { throw 'Check the author details' }
& $git config --local user.name $author
& $git config --local user.email $email
& $git var GIT_AUTHOR_IDENT
```

## 5 Stage, inspect and make the first local commit

Staging selects the proposed snapshot. Review the names, file contents and binary attachments before committing. Stop if you see real credentials, uploads, user data or unexpected files.

```powershell
& $git add -- .gitignore README.md frontend-web mobile-app backend ai-engine docs
if ($LASTEXITCODE -ne 0) { throw 'Staging failed' }
& $git diff --cached --name-status
& $git diff --cached --stat
& $git diff --cached --check
& $git ls-files --stage | Select-String '^160000 '
```

The last command should return nothing. Mode 160000 would mean a nested repository link. The whitespace check can flag existing Markdown line breaks. Inspect each warning before proceeding.

```powershell
& $git commit -m 'Initialize Dispatch AI web prototype and project documentation'
if ($LASTEXITCODE -ne 0) { throw 'Commit failed' }
& $git log -1 --oneline
& $git status --short --branch
```

The first commit stores a local snapshot. Expect one commit and no changed files. A fresh terminal needs the first stage again to set $git and the working directory.

## 6 Connect the project remote

The local folder is named dispatch-ai. Its GitHub destination is [muhammadumair471/FYP](https://github.com/muhammadumair471/FYP). On a fresh machine, clone this repository directly instead of repeating the first-commit steps.

```powershell
$remote = 'https://github.com/muhammadumair471/FYP.git'
if ((& $git remote) -contains 'origin') {
    if ((& $git remote get-url origin) -ne $remote) { throw 'Existing origin differs. Inspect before continuing.' }
} else {
    & $git remote add origin $remote
    if ($LASTEXITCODE -ne 0) { throw 'Remote setup failed' }
}
& $git remote -v
$refs = & $git ls-remote origin
if ($LASTEXITCODE -ne 0) { throw 'Remote access failed' }
if ($refs) { & $git fetch origin; & $git branch -avv }
```

Origin is a local nickname for the destination. Confirm the owner before sending anything. Use Git Credential Manager or browser sign-in when prompted. Never put passwords or tokens in remote URLs, source files or command history.

## 7 Push and verify

Push publishes the committed files and history to the selected GitHub repository. Review the documentation for personal paths and private details before publication. Never force-push over existing work.

```powershell
& $git push -u origin main
if ($LASTEXITCODE -ne 0) { throw 'Push failed' }
& $git status --short --branch
& $git branch -vv
$local = & $git rev-parse HEAD
$published = & $git ls-remote origin refs/heads/main
if ($LASTEXITCODE -ne 0 -or !$published -or ($published -split '\s+')[0] -ne $local) { throw 'Remote main does not match local HEAD' }
Write-Output 'Verified local HEAD matches GitHub main'
```

The -u option records origin/main as the upstream for future pushes.
