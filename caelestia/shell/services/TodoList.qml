pragma Singleton

import QtQuick
import Quickshell
import Quickshell.Io

// The to-do list, which is a note. Uses nothing of Caelestia: the window of the panel asks it for "typingOn", so it has to load in every version.
Singleton {
    id: root

    readonly property string folder: `${Quickshell.env("HOME")}/.local/share/drift`
    property var typingOn: null // The screen whose panel needs the keyboard now
    property string draft // Stays if the panel closes halfway through typing

    property string listPath
    property var tasks: [] // { line, text, done }
    property bool listFailed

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

    // { "todo": path of the note }
    FileView {
        path: `${root.folder}/focus.json`
        printErrors: false
        onLoaded: {
            let todo;
            try {
                todo = JSON.parse(text()).todo;
            } catch (error) {}
            root.listPath = todo ? todo.replace(/^~/, Quickshell.env("HOME")) : `${root.folder}/Focus list.md`;
        }
        onLoadFailed: root.listPath = `${root.folder}/Focus list.md`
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
