# Plan & Plate

Public help for Plan & Plate (Co jemy?) in Polish and English. The site uses static HTML, CSS and inline illustrations. It has no forms, scripts or tracking.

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

The check stages only the 13 pages and stylesheet in a temporary directory, then serves them under a project subpath on loopback. Chromium checks both 320 × 640 and 1440 × 900 layouts, direct loads, reloads, language switches, Tab focus, FAQ controls, navigation targets and text contrast. It checks the contact and account deletion links without opening an email client. Requests are restricted to the staged pages and stylesheet. Local navigation timings are diagnostic. They do not measure hosting or device performance.

## Publish

The Pages workflow runs the checks on pull requests and pushes to `main`, and on manual runs. Only successful runs from `main` outside pull requests can publish. The `--stage` flag saves the tested files in a new `_site/` directory. Only that directory is uploaded. The deployment job has the Pages and identity token permissions.

For a quick static check without Playwright, run `python3 scripts/check_site.py`. This also requires a fresh `_site/` destination. Move any existing output aside before staging again.
