pragma Singleton

import QtQuick
import Quickshell
import Quickshell.Io

// The last 7 days, from Drift. Kept in memory between openings, so the tab is only ever empty once.
Singleton {
    id: root

    property int refCount
    property bool loaded
    property bool failed

    property string device: "both" // What to show: both, phone or laptop. Remembered until the bar starts again
    property var views: ({}) // The same days for each of the three: { average, days }
    readonly property var days: views[device]?.days ?? [] // Oldest first, today last
    readonly property int average: views[device]?.average ?? 0
    property var icons: ({})
    property real now
    property real phoneAt // When the phone last sent its data
    property int driftLimit // Seconds of distracting apps a day that the user allows. 0: not known
    property bool recording: true // Whether Drift is running on this laptop
    readonly property bool phoneLate: phoneAt > 0 && now - phoneAt > 3600

    property string raw

    function format(seconds: var): string {
        if (typeof seconds !== "number")
            return "–"; // Before the device was recorded there is no time, not zero time
        const m = Math.round(seconds / 60);
        if (!m)
            return seconds > 0 ? "<1m" : "0m";
        return m < 60 ? `${m}m` : m % 60 ? `${Math.floor(m / 60)}h ${m % 60}m` : `${m / 60}h`;
    }

    function read(text: string): void {
        if (loaded && text === raw)
            return;
        try {
            const data = JSON.parse(text);
            icons = data.icons;
            now = data.now;
            phoneAt = data.phone_at;
            recording = data.recording;
            driftLimit = data.drift_limit ?? 0;
            views = Object.assign({
                both: {
                    average: data.average,
                    days: data.days
                }
            }, data.by_device);
            raw = text;
            loaded = true;
            failed = false;
        } catch (error) {
            failed = true;
        }
    }

    Process {
        id: drift

        command: ["sh", "-c", 'exec "$HOME/.local/bin/drift" glance']
        stdout: StdioCollector {
            onStreamFinished: root.read(text)
        }
    }

    Timer {
        interval: 15000
        running: root.refCount > 0
        repeat: true
        triggeredOnStart: true
        onTriggered: drift.running = true
    }
}
