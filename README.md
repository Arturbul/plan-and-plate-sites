# Plan & Plate

Public help for Plan & Plate (Co jemy?) in Polish and English. The 13 help and information pages use static HTML, CSS and inline illustrations without scripts. No page uses tracking or forms.

Do not submit account details or deletion requests in public issues.

## Check the site

Run from the repository root with Python 3.10 or later. These commands create an isolated test environment and install Chromium's headless shell.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: -r scripts/requirements.txt
.venv/bin/python -m playwright install --only-shell chromium
.venv/bin/python -B scripts/check_browser.py
```

On Linux, add `--with-deps` to the browser installation command if system libraries are missing. To use an existing compatible Chromium instead, skip that command and set `CHROMIUM_EXECUTABLE` to its absolute path.

The check stages only the 13 pages, stylesheet and isolated reset page. On loopback Chromium checks the help site under a project subpath at both 320 × 640 and 1440 × 900, including direct loads, reloads, language switches, Tab focus, FAQ controls, navigation targets and text contrast. It checks contact and account deletion links without opening an email client. Requests are restricted to the staged pages and stylesheet. Local navigation timings are diagnostic. They do not measure hosting or device performance.

## Temporary password reset for Android QA

The only scripted page is `reset-password/index.html`. Use the canonical HTTPS URL with a trailing slash. The app supplies reset data in a URL fragment. Never put it in a query string, log, screenshot, issue or support request. The page removes the fragment from the address bar, offers a language switch and waits for a user action. The button targets only the QA app through an Android intent. There is no password entry or API call on this page. If the app does not open, reopen the original email link in Chrome on the Android phone with the QA build installed.

Keep the page self-contained. The static check verifies the content security policy and its hashes. After reviewing any change to the inline style or script, use the hashes reported by the checker to update the policy. Review changes to the deployment workflow and other pages on the same origin carefully.

Browser tests intercept the canonical URL locally using the staged file. They check synthetic fragments, language and viewport changes, the one-button handoff, the fixed package and fallback, and the absence of other requests. The browser test does not run Gmail or an Android app.

## Publish

The Pages workflow runs the checks on pull requests and pushes to `main`, and on manual runs. Only successful runs from `main` outside pull requests can publish. The `--stage` flag saves the tested files in a new `_site/` directory. Only that directory is uploaded. The deployment job has the Pages and identity token permissions.

For a quick static check without Playwright, run `python3 scripts/check_site.py`. This also requires a fresh `_site/` destination. Move any existing output aside before staging again.
