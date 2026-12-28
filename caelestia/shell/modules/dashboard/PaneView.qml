pragma ComponentBehavior: Bound

import QtQuick
import Quickshell
import Caelestia.Services
import qs.components
import qs.services

// Shows one tab and slides straight to the next one. Caelestia's own view slides past all the tabs in between and
// builds each of them on the way, which makes it stutter. Here they are built one by one while nothing moves.
Item {
    id: root

    required property list<var> tabs
    required property int wanted
    property int current: -1 // The shown tab. Follows "wanted" as soon as that one is built
    property int previous: -1
    property int side: 1
    property real slide: 1
    property int built // How many may be built before they are asked for
    readonly property Item currentItem: {
        panes.count; // Trigger update on count change
        return panes.itemAt(current);
    }

    function go(): void {
        const to = panes.itemAt(wanted) as Loader;
        if (wanted === current || to?.status !== Loader.Ready)
            return;
        previous = current;
        side = wanted > current ? 1 : -1;
        if (previous >= 0)
            sliding.restart(); // Before the change below, so that the old tab stays until it is out of sight
        current = wanted;
    }

    // Everything in a tab that keeps a service working, such as the audio visualiser or the CPU meter
    function users(item: var, found: var): var {
        for (const x of item?.data ?? []) {
            if (x instanceof ServiceRef && x.service)
                found.push({
                    ref: x,
                    service: x.service
                });
            users(x, found);
        }
        return found;
    }

    implicitWidth: currentItem?.implicitWidth ?? 0
    implicitHeight: currentItem?.implicitHeight ?? 0
    onWantedChanged: go()

    Anim {
        id: sliding

        target: root
        property: "slide"
        from: 0
        to: 1
    }

    Timer {
        interval: root.built ? 120 : 700 // The panel is still opening at first
        running: root.built < panes.count && !sliding.running
        repeat: true
        onTriggered: root.built++
    }

    Repeater {
        id: panes

        model: ScriptModel {
            values: root.tabs
        }

        delegate: Loader {
            required property int index
            required property var modelData
            readonly property real far: Math.max(root.width, implicitWidth) + 24

            x: index === root.current ? root.side * (1 - root.slide) * far : -root.side * root.slide * far
            visible: index === root.current || (index === root.previous && sliding.running)
            asynchronous: index !== root.wanted // One that was clicked is finished at once, before anything moves
            active: index === root.wanted || index === root.current || (index === root.previous && sliding.running) || (index < root.built && !(playing && modelData.iconName === "queue_music")) // Media goes on moving unseen during a song
            sourceComponent: modelData.component
            property var found: []
            readonly property bool playing: Players.active?.isPlaying ?? false

            // A hidden tab stays in memory but does no work, and nothing listens to the sound while no music plays
            function rest(): void {
                for (const x of found) {
                    const audio = x.service === Audio.cava || x.service === Audio.beatTracker;
                    x.ref.service = visible && (playing || !audio) ? x.service : null;
                }
            }

            onVisibleChanged: rest()
            onActiveChanged: {
                if (!active)
                    found = [];
            }
            onPlayingChanged: rest()
            onLoaded: {
                found = root.users(item, []);
                rest();
                root.go();
            }
        }
    }
}
