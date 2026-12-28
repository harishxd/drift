# Drift

Screen time for your laptop **and** phone, in one place, that Claude or any free AI can read.

- **Laptop** (Windows, Linux): which app, which site, which video, and for how long. No browser extension.
- **Phone** (Android 10 or newer): every app, unlocks, and how long you were on calls.
- **Warnings** when you have been on something distracting for 10 minutes. Ignore one and the next comes sooner.
- **Private**: no account and no Drift server. Your data stays on your devices.

| Laptop | Phone |
| --- | --- |
| ![Laptop dashboard](docs/laptop.png) | ![Phone dashboard](docs/phone.png) |

*(Made-up data. [Week view](docs/week.png))*

## Install

Downloads are on the [releases page](https://github.com/harishxd/drift/releases/latest).

**Windows**: open `Drift.exe`. It installs itself, starts with Windows and opens the dashboard. The file is not signed, so Windows may say "Windows protected your PC". Choose *More info*, then *Run anyway*. If it asks about the firewall, allow private networks, or the phone can't connect. To remove it, run `%LOCALAPPDATA%\Drift\app\Drift.exe uninstall`.

**Linux**: needs Python 3 and `notify-send`. Unpack `drift-linux.tar.gz` somewhere permanent and run `./install.sh`. The dashboard is at <http://127.0.0.1:8377>. If you use a firewall, open port 8378 to your home network for the phone, for example `sudo ufw allow from 192.168.0.0/16 to any port 8378`.

Works on Hyprland and X11. Sway support is written but untested. **GNOME and KDE on Wayland are not supported**, because they don't tell programs which window is open. Log in with X11 there.

**Android**: open `Drift.apk` and follow the cards at the top of the app. If Android blocks usage access, open *Settings, Apps, Drift*, tap the three dots and choose *Allow restricted settings*.

**Connect them**: on the laptop open *Settings* (the sliders button) and choose *Connect phone*. In the phone app open *Settings*, choose *Connect laptop* and scan the code. Both must be on the same Wi-Fi. After that they sync by themselves.

There is no Mac or iPhone version.

## On a Caelestia desktop

If your Linux desktop uses the [Caelestia shell](https://github.com/caelestia-dots/shell), Drift can sit in the panel that drops down from the top of the screen, as a tab in the place of Weather. It takes its colours from your theme.

![Screen time tab in Caelestia](docs/caelestia.png)

*(Made-up data.)*

Install Drift first, then run `python3 caelestia/install.py`, log out and log in again. The three buttons under the ring show both devices together, only the mobile, or only the laptop. Point at an app to see when you used it, click it to see its week, and click a day to look at that day.

Your Dashboard gets a to-do list, in the place of the weather and the three small meters that Performance has too. Changing tabs is smoother as well: the panel slides straight to the tab you click, while Caelestia slides past every tab in between and builds each of them on the way.

![Dashboard with a to-do list](docs/dashboard.png)

*(Made-up data.)*

The to-do list is a normal Markdown note with `- [ ]` lines, at `~/.local/share/drift/Focus list.md`. To use your own note, for example one in Obsidian, put `{"todo": "~/path/to/note.md"}` in `~/.local/share/drift/focus.json` before you log in. The rest of the note is left as it is.

Caelestia's own files are not changed. When Caelestia is updated it is all put in again by itself, and if it doesn't fit the new version you get the normal panel back. Take it out with `python3 caelestia/install.py --remove`. Tested with Caelestia 2.5.0. Programs in `~/.config/drift/caelestia.d` are run with the folder of each new copy, for your own changes to the shell.

For other bars and widgets, `drift glance` prints the last 7 days as JSON: both devices together, and each of them alone.

## Ask an AI, for free

**Any AI chat** (ChatGPT, Gemini, Claude, on any plan): press the star button at the top. The laptop copies a text to paste, the phone opens the share menu. It is plain text with your day in it.

**Claude Desktop**: download `drift.mcpb`, then in Claude Desktop open *Settings, Extensions, Advanced settings, Install extension* and pick it. Now ask "What distracted me today?" Claude reads the live data itself. Anthropic's help pages describe desktop extensions as available on the free plan. Drift must be running.

**Claude Code** on Linux: `claude mcp add -s user drift -- ~/.local/bin/drift mcp`

What you send to an AI goes to that AI's company. Nothing is sent until you ask.

## Privacy

- The dashboard answers only to your own computer.
- Phone and laptop talk directly over your Wi-Fi. Messages are encrypted with the key in the QR code. Anyone who has that code and is on your network could read your screen time, so don't share it.
- Private windows are counted as "Private window", with no title or address.
- Contact names from the call log are shown on your own devices. Phone numbers never leave the phone.
- The code scanner is Google's, from Play services. Google may collect its own usage data about the scanner. You can type the code instead.
- Data is in `~/.local/share/drift` on Linux and `%LOCALAPPDATA%\Drift` on Windows.

## Good to know

Pages are named by matching the window title to your browser's own history. Unlisted pages show only as "Unlisted page". If a site is in the wrong group, click the app in the laptop dashboard and change it.

How it all works, in plain English: [docs/HOW-IT-WORKS.md](docs/HOW-IT-WORKS.md).

How it compares with other apps: [docs/comparison.md](docs/comparison.md).

Tests: `python3 -m unittest tests/test_drift.py tests/test_caelestia.py`. Android build: `cd android && ./gradlew assembleRelease` (JDK 17).

MIT licence. `web/qrcode.js` is by Kazuhiko Arase, MIT.
