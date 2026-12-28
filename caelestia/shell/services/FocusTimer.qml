pragma Singleton

import QtQuick
import Quickshell
import Quickshell.Io

// The focus timer and the to-do list. Both live here and not in the tab, so the timer goes on with the panel closed.
// Uses nothing of Caelestia: the window of the panel asks it for "typingOn", so it has to load in every version.
Singleton {
    id: root

    readonly property string folder: `${Quickshell.env("HOME")}/.local/share/drift`
    readonly property var lengths: ({
            focus: 25,
            short: 5,
            long: 15
        }) // In minutes

    property string mode: "focus"
    property int length: 25 * 60 // Of this round, in seconds
    property real endsAt // When a running round is over, in seconds. 0: not running
    property real kept: length // What is left while it is paused
    property real now: Date.now() / 1000
    property string day
    property int rounds // Finished focus rounds today
    property int focused // Seconds in finished focus rounds today
    readonly property bool running: endsAt > 0
    readonly property real left: running ? Math.max(0, endsAt - now) : kept
    readonly property bool begun: running || kept < length

    property var typingOn: null // The screen whose panel needs the keyboard now
    property string draft // Stays if the panel closes halfway through typing

    property string listPath
    property var tasks: [] // { line, text, done }
    property bool listFailed

    function today(): string {
        return Qt.formatDate(new Date(), "yyyy-MM-dd");
    }

    function newDay(): void {
        if (day !== today()) {
            day = today();
            rounds = 0;
            focused = 0;
        }
    }

    function choose(name: string): void {
        mode = name;
        length = lengths[name] * 60;
        endsAt = 0;
        kept = length;
        save();
    }

    function toggle(): void {
        now = Date.now() / 1000;
        if (running) {
            kept = left;
            endsAt = 0;
        } else {
            endsAt = now + kept;
        }
        save();
    }

    function change(minutes: int): void {
        now = Date.now() / 1000;
        const to = Math.max(60, Math.min(180 * 60, length + minutes * 60));
        const by = to - length;
        if (left + by < 1)
            return;
        length = to;
        if (running)
            endsAt += by;
        else
            kept += by;
        save();
    }

    function finish(): void {
        const was = mode;
        const late = now - endsAt > 60; // The laptop was asleep or off when it ended
        newDay();
        if (was === "focus") {
            rounds++;
            focused += length;
        }
        choose(was !== "focus" ? "focus" : rounds % 4 ? "short" : "long");
        const title = was === "focus" ? "Focus round done" : "Break is over";
        const text = was === "focus" ? `Round ${rounds} today. Take a break of ${lengths[mode]} minutes.` : "Ready for the next focus round?";
        Quickshell.execDetached(["notify-send", "-a", "Drift", "-i", "alarm-symbolic", title, text]);
        if (!late)
            Quickshell.execDetached(["sh", "-c", "pw-play /usr/share/sounds/freedesktop/stereo/complete.oga || paplay /usr/share/sounds/freedesktop/stereo/complete.oga"]);
    }

    function save(): void {
        if (!store.ready)
            return;
        const all = store.all;
        all.timer = {
            mode,
            length,
            endsAt,
            kept,
            day,
            rounds,
            focused
        };
        store.setText(JSON.stringify(all, null, 2) + "\n");
    }

    // The list is a normal note with "- [ ] " lines. Everything else in it is left as it is.
    function parse(text: string): void {
        const found = [];
        text.split("\n").forEach((l, line) => {
            const m = l.match(/^\s*[-*] \[([ xX])\] (.*\S)\s*$/);
            if (m)
                found.push({
                    line,
                    text: m[2],
                    done: m[1] !== " "
                });
        });
        tasks = found;
    }

    function current(): var {
        note.reload();
        note.waitForJob();
        return listFailed ? null : note.missing ? "" : note.text();
    }

    function write(text: string): void {
        note.missing = false;
        note.setText(text);
        parse(text);
    }

    function add(text: string): bool {
        const said = text.replace(/\s+/g, " ").trim();
        const old = said ? current() : null;
        if (old === null)
            return false;
        const lines = (old || "# Focus list\n").replace(/\n+$/, "").split("\n");
        // After the last task, so that text under the list stays under it
        const last = lines.reduce((at, l, i) => /^\s*[-*] \[[ xX]\] /.test(l) ? i : at, -1);
        if (last < 0)
            lines.push("", `- [ ] ${said}`);
        else
            lines.splice(last + 1, 0, `- [ ] ${said}`);
        write(lines.join("\n") + "\n");
        return true;
    }

    function edit(task: var, remove: bool): void {
        const old = current();
        if (!old)
            return;
        const lines = old.split("\n");
        const same = l => (l ?? "").replace(/^\s*[-*] \[[ xX]\] /, "").trim() === task.text && /^\s*[-*] \[[ xX]\] /.test(l ?? "");
        // The note may have changed on the phone since it was shown
        const at = same(lines[task.line]) ? task.line : lines.findIndex(same);
        if (at < 0)
            return parse(old);
        if (remove)
            lines.splice(at, 1);
        else
            lines[at] = lines[at].replace(/\[[ xX]\]/, task.done ? "[ ]" : "[x]");
        write(lines.join("\n"));
    }

    function openList(): void {
        // In Obsidian if the note is in a vault
        Quickshell.execDetached(["sh", "-c", 'd=$(dirname "$1"); while [ "$d" != / ] && [ ! -d "$d/.obsidian" ]; do d=$(dirname "$d"); done; [ "$d" != / ] && exec xdg-open "obsidian://open?path=$2"; exec xdg-open "$1"', "sh", listPath, encodeURIComponent(listPath)]);
    }

    Timer {
        interval: 250
        running: root.running
        repeat: true
        triggeredOnStart: true
        onTriggered: {
            root.now = Date.now() / 1000;
            if (root.now >= root.endsAt)
                root.finish();
        }
    }

    // { "todo": path of the note, "timer": ... }
    FileView {
        id: store

        property bool ready
        property var all: ({})

        path: `${root.folder}/focus.json`
        blockLoading: true // So that nothing is done before the last state is back
        printErrors: false
        onLoaded: {
            if (ready)
                return;
            try {
                all = JSON.parse(text());
            } catch (error) {
                all = {};
            }
            const t = all.timer ?? {};
            root.mode = root.lengths[t.mode] ? t.mode : "focus";
            root.length = t.length > 0 ? t.length : root.lengths[root.mode] * 60;
            root.kept = t.kept > 0 ? t.kept : root.length;
            root.day = t.day ?? "";
            root.rounds = t.rounds ?? 0;
            root.focused = t.focused ?? 0;
            root.endsAt = t.endsAt > 0 ? t.endsAt : 0;
            root.newDay();
            ready = true;
            root.listPath = all.todo ? all.todo.replace(/^~/, Quickshell.env("HOME")) : `${root.folder}/Focus list.md`;
        }
        onLoadFailed: error => {
            root.newDay();
            ready = error === FileViewError.FileNotFound; // Never write over a file that could not be read
            root.listPath = `${root.folder}/Focus list.md`;
        }
    }

    FileView {
        id: note

        property bool missing

        path: root.listPath
        watchChanges: true
        printErrors: false
        onFileChanged: reload()
        onLoaded: {
            missing = false;
            root.listFailed = false;
            root.parse(text());
        }
        onLoadFailed: error => {
            missing = error === FileViewError.FileNotFound;
            root.listFailed = !missing && root.listPath !== "";
            root.tasks = [];
        }
    }
}
