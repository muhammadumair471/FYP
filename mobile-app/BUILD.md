# Expo client builds

Mobile is built separately from the [Compose services](../docs/DEPLOYMENT.md). EXPO_PUBLIC_API_URL is embedded in the client. Use only a public URL here. Never provide database, signing or JWT secrets to Expo variables. Restart Metro after changing the URL. Rebuild release artifacts for a different environment.

## Android development

With Compose running, the Android emulator uses the host alias 10.0.2.2. The native Windows API, if used instead, defaults to port 8000. Use fictional data over HTTP.

```powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\mobile-app'
npm.cmd ci
if ($LASTEXITCODE) { throw 'Install failed' }
npm.cmd test
if ($LASTEXITCODE) { throw 'Tests failed' }
$env:EXPO_PUBLIC_API_URL = 'http://10.0.2.2:18000/api/v1'
npm.cmd run android
```

For a physical phone localhost points to the handset. Use a trusted private Wi-Fi network. Find the PC's private IPv4 address with ipconfig. Bind only the API to that address, permit the test device through the private firewall if needed and never forward the port on a router. Changing the binding replaces loopback access, so use the same Wi-Fi address for the Vite proxy if running web concurrently.

```powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai'
$env:DISPATCH_BIND_IP = (Read-Host 'PC Wi-Fi IPv4 address').Trim()
if ([ipaddress]::Parse($env:DISPATCH_BIND_IP).AddressFamily -ne 'InterNetwork' -or $env:DISPATCH_BIND_IP -eq '0.0.0.0') { throw 'Use the specific Wi-Fi IPv4 address' }
docker compose up -d --no-deps --wait backend
if ($LASTEXITCODE) { throw 'API unavailable' }
Set-Location mobile-app
$env:EXPO_PUBLIC_API_URL = "http://$($env:DISPATCH_BIND_IP):18000/api/v1"
Invoke-RestMethod "$env:EXPO_PUBLIC_API_URL/health/db"
npm.cmd start
```

Verify the health URL in the phone browser, then scan the Expo Go QR code with a compatible SDK 58 client. Use HTTPS if the device blocks HTTP. After testing, stop Metro with Ctrl+C and restore the original binding from that same terminal.

```powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai'
$env:DISPATCH_BIND_IP = '127.0.0.1'
docker compose up -d --no-deps --wait backend
```

## Staging and release

Use different HTTPS API hosts for staging and production. Supply the correct environment's actual address ending in /api/v1. The release client rejects plain HTTP.

```powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\mobile-app'
$env:EXPO_PUBLIC_API_URL = (Read-Host 'Target HTTPS API URL including /api/v1').TrimEnd('/')
node --input-type=module -e "import { endpoint } from './src/api.mjs'; endpoint(process.env.EXPO_PUBLIC_API_URL, false)"
if ($LASTEXITCODE) { throw 'Invalid release API URL' }
npm.cmd run bundle -- --max-workers 2 --output-dir "dist/check-$([guid]::NewGuid())"
```

This exports an Android JavaScript bundle. A signed APK, AAB or iOS archive requires separate native build tooling, authorized signing credentials and a chosen release workflow. No EAS project, signing account or store submission is assumed. Verify secure storage, expiry, image permissions, customer and carrier flows on staging devices before release.
