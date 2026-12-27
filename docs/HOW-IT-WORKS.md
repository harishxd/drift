# How Drift works

A plain-English guide. You don't need to know programming to follow it.

## The short version

1. A small program on the **laptop** notes which window you are using.
2. An app on the **phone** reads Android's own record of which apps you used.
3. The two **swap files**, so both have everything.
4. The same **dashboard** opens on both.
5. An **AI** can read the numbers and tell you what distracts you.

```mermaid
flowchart LR
    L[Laptop program] --> LD[(Laptop database)]
    P[Phone app] --> PD[(Phone database)]
    LD --> LF[laptop.json]
    PD --> PF[phone.json]
    LF <-- sync --> PF
    LF --> DASH[Dashboard on both]
    PF --> DASH
    LD --> AI[Claude or another AI]
```

There is no Drift website, account or server in the middle.

## 1. The laptop part

It starts when you sign in and runs quietly in the background.

- **Which window?** The system tells Drift when you switch windows. It also checks every 5 seconds.
- **Which website?** A browser window only shows a page title. Drift looks that title up in the browser's own history, which is already on your laptop, to find the site. That is why no browser extension is needed.
- **Are you there?** After 3 minutes without keyboard or mouse it stops counting. If a video is playing in front of you, it keeps counting for up to 90 minutes.
- **Private windows** are counted as "Private window", without a title or address.

Everything goes into one database file on the laptop, saved about every 15 seconds.

## 2. The phone part

Android already records when each app opens and closes. After you allow "usage access", Drift reads that record.

- About every 5 minutes, while the phone is in use, it wakes for a moment, saves what is new, and sleeps again.
- Android forgets the details after about a week, so Drift keeps its own copy for 30 days.
- **Calls** come from the call log: when, how long, and the contact's name. Phone numbers are never saved.
- **Unlocks** are counted too.

## 3. Sorting apps into groups

Every app and site is Focus, Chat, **Distracting** or Other. The starting list is in `web/rules.json`. If one is wrong, click the app in the laptop dashboard and choose another group. The phone follows.

On the dashboard, the ring shows your three biggest apps, each with its icon on its own piece. Grey is everything else. The **Apps / Focus** switch changes the ring to focus (blue), distracting (orange) and the rest (grey).

## 4. Warnings

There are two kinds, on both laptop and phone:

- **Too long in a row:** after 10 minutes on distracting things. If you ignore it, the next comes sooner.
- **Daily limit:** after 60 minutes of distracting time in a day, then again for every 15 minutes more.

A break of about 2 minutes starts the "in a row" count again. You can change both numbers in Settings on the laptop.

## 5. How laptop and phone share data

Each side writes one file: `laptop.json` and `phone.json`. They only need to swap them. There are two ways:

- **QR code (for most people).** The laptop shows a code that holds a secret key. The phone scans it. After that they talk directly over your Wi-Fi, encrypted with that key. A device without the key gets no answer.
- **Syncthing (if you already use it).** Share the two sync folders and Syncthing carries the files.

If you use both devices at the same moment, that time is counted **once** in the total.

## 6. The dashboard

It is one web page, `web/index.html`. The laptop shows it at `http://127.0.0.1:8377`, an address only that laptop can open. The phone app has the same page built in.

When data arrives, the page adds up every day once. Tapping another day only shows numbers that are ready, so it is instant.

- **Apps:** what you used. Tap one for its last 14 days and the times you opened it.
- **Timeline:** what you did, with start and end times.
- **Calls:** who, when and how long.

## 7. How an AI reads it

| Way | Who it is for | What happens |
| --- | --- | --- |
| Star button | Any AI, also free plans | Makes a text summary for you to paste or share |
| `drift.mcpb` | Claude Desktop | Claude asks Drift directly when you ask a question |
| `drift mcp` | Claude Code | The same, for the terminal |
| Private GitHub repository | An AI that can read GitHub | Optional. Every 30 minutes the laptop saves a daily summary there |

The direct connection uses MCP, a standard way for an AI to use a program. Drift offers it small tools, such as "screen time for this day" or "what is open right now".

The GitHub summary has app names, times, call totals and the titles of YouTube videos watched on the laptop. It leaves out who called, and unknown websites are only counted as "Other websites".

What an AI reads goes to that AI's company.

## 8. What is in each folder

| Folder | What it is |
| --- | --- |
| `laptop/drift/` | The laptop program (Python) |
| `android/` | The phone app (Kotlin) |
| `web/` | The dashboard and the starting list of groups |
| `claude-extension/` | The add-on for Claude Desktop |
| `caelestia/` | The Screen time tab for the Caelestia desktop, and its installer |
| `tests/` | Automatic checks, and made-up demo data |
| `.github/workflows/` | Tells GitHub to test every change and build the downloads |

The main laptop files:

| File | Job |
| --- | --- |
| `system.py` | Asks Windows or Linux which window is open |
| `browser.py` | Finds which website it is |
| `tracker.py` | Counts the time and decides when to warn |
| `db.py`, `report.py` | Store the time, and add it up |
| `pair.py`, `sync.py` | QR pairing, and swapping files |
| `server.py` | Shows the dashboard |
| `mcp.py` | Answers Claude |

## 9. When something is wrong

- **Dashboard doesn't open (Linux):** `systemctl --user restart drift`, then `journalctl --user -u drift -n 30` to see why.
- **Dashboard doesn't open (Windows):** open `Drift.exe` again. The log is `%LOCALAPPDATA%\Drift\log.txt`.
- **The tab in Caelestia is gone after an update:** the new version changed the panel. Get the newest Drift and run `python3 caelestia/install.py` again.
- **Phone doesn't connect:** use the same Wi-Fi, and allow port 8378 in the laptop's firewall.
- **Phone shows nothing:** check that usage access is on for Drift, then open the app once.
- **No laptop time on GNOME or KDE:** these don't tell programs which window is open when they use Wayland. Log in with X11.
