# Dispatch AI web shell

The JavaScript web client runs without a backend. The landing page retains the existing marketplace demo. No private fleet, admin or mobile screens are included in this milestone.

## Run in Windows PowerShell

Open the existing project in VS Code. For a fresh checkout, run the following from PowerShell. Node 22.20.0 and npm 10.9.3 were used for verification.

~~~powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\frontend-web'
node --version
npm.cmd --version
npm.cmd ci
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed' }
npm.cmd run dev -- --strictPort
~~~

For the already installed project, skip npm.cmd ci. Open http://localhost:5173/ and use Ctrl+C in the running terminal to stop Vite. If the port is busy, check whether the existing server is already running before starting a second one.

The home screen shows the Dispatch AI logo, a Pakistani truck, freight search, and sample listings marked Demo. At widths up to 1000 px the links collapse into a menu. Tab enters the menu after opening it. Escape closes it and returns focus. Find loads opens /loads. The local profile dashboard at /dashboard redirects guests home. Unknown routes also return home. BrowserRouter requires an index.html fallback for frontend routes in deployment. Preserve /api/v1 for the backend.

## Dependencies and styling

React Router and Lucide were present. The only added package was Axios, installed with npm.cmd install axios. The committed lockfile fixes the dependency versions for fresh installs. Avoid scaffolding another Vite project in this directory.

This project follows the [official Tailwind Vite guide](https://tailwindcss.com/docs/installation/using-vite). Tailwind CSS 4 uses tailwindcss and @tailwindcss/vite. The plugin in [vite.config.js](vite.config.js) runs alongside React. The first line of [src/style.css](src/style.css) imports tailwindcss. Tailwind detects classes automatically. This setup does not require the legacy init -p command, a manual content list, PostCSS configuration or the three Tailwind 3 directives.

## File map

| File | Purpose |
|---|---|
| [package.json](package.json) and [lockfile](package-lock.json) | Dependencies and npm commands |
| [src/main.jsx](src/main.jsx) | Browser router, local demo provider, font and styles |
| [src/routes/AppRoutes.jsx](src/routes/AppRoutes.jsx) | Home, listing and dashboard route definitions |
| [src/layouts/SiteLayout.jsx](src/layouts/SiteLayout.jsx) | Shared header, skip link and nested route outlet |
| [src/components/Brand.jsx](src/components/Brand.jsx) | Wordmark and home link |
| [src/components/Navigation.jsx](src/components/Navigation.jsx) | Active routes, responsive menu and profile actions |
| [src/components/RouteSearch.jsx](src/components/RouteSearch.jsx) | Route and vehicle search using query parameters |
| [src/components/Dialog.jsx](src/components/Dialog.jsx) | Accessible dialog and form controls |
| [src/pages/LandingPage.jsx](src/pages/LandingPage.jsx) | Branded introduction and local listings preview |
| [src/pages/LoadBoard.jsx](src/pages/LoadBoard.jsx) | Existing marketplace and personal demo listings |
| [src/context/DemoContext.jsx](src/context/DemoContext.jsx) | Demo state, forms and booking actions |
| [src/hooks/useDemo.js](src/hooks/useDemo.js) | Shared context access |
| [src/services/api.js](src/services/api.js) | Axios client for future integration |
| [src/utils/format.js](src/utils/format.js) | PKR and date formatting |
| [src/market.js](src/market.js) | Existing local storage and fixture rules |
| [shell.spec.js](shell.spec.js) and [market.spec.js](market.spec.js) | Navigation and booking regression tests |

The Axios client defaults to /api/v1 and accepts a public VITE_API_BASE_URL override. No API calls run yet. Never put tokens, passwords or private keys in a VITE_ variable. The demo uses browser-local data and fictional profiles. A client-side redirect is only a navigation convenience. Real authentication and company permissions require the backend.

## Verify in a second PowerShell window

~~~powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\frontend-web'
npm.cmd ls react react-dom react-router-dom axios lucide-react vite tailwindcss @tailwindcss/vite --depth=0
npm.cmd run build
if ($LASTEXITCODE -ne 0) { throw 'Production build failed' }
npm.cmd test -- --workers=1
if ($LASTEXITCODE -ne 0) { throw 'Browser verification failed' }
~~~

Playwright uses installed Microsoft Edge. Expect a production bundle in dist and four passing tests covering 360, 768 and 1366 px navigation plus the existing customer and transporter journey. These are browser checks against local demo data.
