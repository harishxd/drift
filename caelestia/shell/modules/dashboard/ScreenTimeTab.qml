pragma ComponentBehavior: Bound

import "screentime"
import QtQuick
import QtQuick.Layouts
import Quickshell
import Caelestia.Config
import Caelestia.I18n
import qs.components
import qs.components.controls
import qs.components.misc
import qs.services

Item {
    id: root

    property ScreenState screenState
    property bool shown // The bars grow when the panel opens
    property int back // Which day is shown, counted back from today
    property string pointed // The app under the pointer in the list
    property string picked // The app that was clicked: the week shows only that one
    readonly property string lit: ring.pointed || pointed || picked
    property var slots: apps.slice(0, 3).map(a => a.name) // Which app has which of the 3 colours

    readonly property var day: ScreenTime.days[ScreenTime.days.length - 1 - back] ?? null // Of the chosen device
    readonly property var whole: ScreenTime.views.both?.days[ScreenTime.days.length - 1 - back] ?? null // Of both devices
    readonly property string device: ScreenTime.device
    readonly property bool unknown: day?.total === null // The device was not recorded yet
    readonly property bool noPhone: unknown && device === "phone" && !ScreenTime.phoneAt
    readonly property var apps: (day?.apps ?? []).slice(0, 6)
    readonly property color quiet: Qt.tint(Colours.palette.m3surfaceContainer, Qt.alpha(Colours.palette.m3primary, 0.36))
    readonly property color accent: slots.includes(picked) ? hue(picked) : Colours.palette.m3primary
    readonly property var litApp: lit ? day?.apps.find(a => a.name === lit) ?? parts.find(p => p.name === lit) ?? ({
            name: lit,
            seconds: 0
        }) : null
    // Three colours of the theme that are easy to tell apart: in some themes the first three are nearly the same
    readonly property var hues: {
        const p = Colours.palette;
        const rest = [p.m3tertiary, p.m3success, p.m3secondary, p.term3, p.term5, p.term1, p.term2, p.term6, p.term4];
        const got = [p.m3primary];
        const apart = c => Math.min(...got.map(g => Math.sqrt(2 * (c.r - g.r) ** 2 + 4 * (c.g - g.g) ** 2 + 3 * (c.b - g.b) ** 2)));
        while (got.length < 3)
            got.push(rest.find(c => apart(c) >= 0.34) ?? rest.reduce((a, b) => apart(b) > apart(a) ? b : a));
        return got;
    }
    readonly property var parts: {
        const three = apps.slice(0, 3);
        const sum = three.reduce((s, a) => s + a.seconds, 0);
        const total = day?.total ?? 0;
        // Laptop and phone at the same moment count once in the total, so the apps can add up to more
        const fit = sum > total ? total / sum : 1;
        const parts = [0, 1, 2].map(i => ({
                    name: three[i]?.name ?? "",
                    seconds: (three[i]?.seconds ?? 0) * fit,
                    colour: hue(three[i]?.name)
                }));
        parts.push({
            name: "Everything else",
            seconds: Math.max(0, total - sum * fit),
            colour: quiet
        });
        return parts;
    }

    // The line under the big number
    readonly property var note: {
        const today = back === 0;
        const delta = (day?.total ?? 0) - (day?.usual ?? 0);
        const twice = device === "both" ? (day?.phone ?? 0) + (day?.laptop ?? 0) - (day?.total ?? 0) : 0;
        if (!day || unknown)
            return {
                text: ""
            };
        if (litApp)
            return {
                text: `${Math.round(litApp.seconds / Math.max(1, day.total) * 100)}% of the day`
            };
        if (today && device !== "phone" && !ScreenTime.recording)
            return {
                text: "Laptop not recording",
                colour: Colours.palette.m3error
            };
        // With hours missing, a comparison would only mislead
        if (today && device !== "laptop" && ScreenTime.phoneLate)
            return {
                text: `Mobile until ${new Date(ScreenTime.phoneAt * 1000).toLocaleTimeString(Qt.locale(), Units.twelveHourClock ? "h:mm AP" : "hh:mm")}`
            };
        if (day.usual_days)
            return Math.abs(delta) < 300 ? {
                text: "About as usual"
            } : {
                text: `${ScreenTime.format(Math.abs(delta))} ${delta < 0 ? "below" : "above"} usual`,
                colour: delta < 0 ? Colours.palette.m3success : Colours.palette.m3tertiary
            };
        // Why phone and laptop can add up to more than the total
        return {
            text: twice >= 300 ? `${ScreenTime.format(twice)} on both at once` : ""
        };
    }

    function hue(name: string): color {
        const i = slots.indexOf(name);
        return name && i >= 0 ? hues[i] : Qt.tint(Colours.palette.m3surfaceContainer, Qt.alpha(Colours.palette.m3primary, 0.6));
    }

    function pick(name: string): void {
        picked = name === picked || name === parts[3].name ? "" : name;
    }

    function hoursOf(name: string): var {
        return day?.apps.find(a => a.name === name)?.hours ?? null;
    }

    function show(device: string): void {
        ScreenTime.device = device;
        if (!ScreenTime.days.some(d => d.apps.some(a => a.name === picked)))
            picked = ""; // That app is only on the other device
    }

    // An app that stays in the top 3 keeps its colour from one day to the next
    function paint(): void {
        const three = apps.slice(0, 3).map(a => a.name);
        const next = [0, 1, 2].map(i => three.includes(slots[i]) ? slots[i] : null);
        for (const n of three) {
            if (!next.includes(n))
                next[next.indexOf(null)] = n;
        }
        if (next.some((n, i) => n !== (slots[i] ?? null)))
            slots = next;
    }

    onAppsChanged: paint()
    Component.onCompleted: shown = true

    implicitWidth: 1129
    implicitHeight: 440

    Loader {
        active: root.visible // Asks for new numbers only while it can be seen
        sourceComponent: Ref {
            service: ScreenTime
        }
    }

    RowLayout {
        anchors.fill: parent
        spacing: Tokens.spacing.medium
        visible: !broken.visible

        StyledRect {
            Layout.preferredWidth: 340
            Layout.fillHeight: true
            color: Colours.tPalette.m3surfaceContainer
            radius: Tokens.rounding.extraLarge

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: Tokens.padding.large
                spacing: 0

                RowLayout {
                    Layout.fillWidth: true

                    IconButton {
                        isRound: true
                        icon: "chevron_left"
                        type: IconButton.Text
                        font: Tokens.font.icon.builders.small.weight(Font.Bold).build()
                        padding: Tokens.padding.small
                        disabled: root.back >= ScreenTime.days.length - 1
                        onClicked: root.back++
                    }

                    Item {
                        Layout.fillWidth: true
                    }

                    ColumnLayout {
                        spacing: 0

                        StyledText {
                            Layout.alignment: Qt.AlignHCenter
                            text: root.back === 0 ? "Today" : root.back === 1 ? "Yesterday" : root.day ? new Date(root.day.start * 1000).toLocaleDateString(Qt.locale(), "dddd") : ""
                            color: Colours.palette.m3primary
                            font: Tokens.font.title.medium
                        }

                        StyledText {
                            Layout.alignment: Qt.AlignHCenter
                            text: root.day ? new Date(root.day.start * 1000).toLocaleDateString(Qt.locale(), root.back < 2 ? "dddd, d MMMM" : "d MMMM yyyy") : ""
                            color: Colours.palette.m3onSurfaceVariant
                            font: Tokens.font.body.small
                        }
                    }

                    Item {
                        Layout.fillWidth: true
                    }

                    IconButton {
                        isRound: true
                        icon: "chevron_right"
                        type: IconButton.Text
                        font: Tokens.font.icon.builders.small.weight(Font.Bold).build()
                        padding: Tokens.padding.small
                        disabled: root.back === 0
                        onClicked: root.back--
                    }
                }

                Ring {
                    id: ring

                    Layout.alignment: Qt.AlignHCenter
                    Layout.fillHeight: true
                    Layout.topMargin: Tokens.spacing.small
                    Layout.bottomMargin: Tokens.spacing.medium
                    Layout.preferredWidth: height
                    parts: root.parts
                    lit: root.lit
                    onTapped: name => root.pick(name)

                    ColumnLayout {
                        anchors.centerIn: parent
                        spacing: 0
                        opacity: ScreenTime.loaded ? 1 : 0

                        StyledText {
                            Layout.alignment: Qt.AlignHCenter
                            Layout.maximumWidth: 150
                            text: root.litApp?.name ?? "Screen time"
                            color: Colours.palette.m3onSurfaceVariant
                            font: Tokens.font.body.small
                            elide: Text.ElideRight
                        }

                        BigTime {
                            Layout.alignment: Qt.AlignHCenter
                            seconds: root.litApp?.seconds ?? root.day?.total ?? 0
                            unknown: root.unknown
                            size: 40
                        }

                        // Always there, so that the number stays in its place
                        StyledText {
                            Layout.alignment: Qt.AlignHCenter
                            text: root.note.text || " "
                            color: root.note.colour ?? Colours.palette.m3onSurfaceVariant
                            font: Tokens.font.label.builders.small.weight(Font.Medium).build()
                        }
                    }
                }

                DeviceSwitch {
                    Layout.fillWidth: true
                    day: root.whole
                    onChosen: device => root.show(device)
                }
            }
        }

        StyledRect {
            Layout.preferredWidth: 355
            Layout.fillHeight: true
            color: Colours.tPalette.m3surfaceContainer
            radius: Tokens.rounding.extraLarge

            ColumnLayout {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top
                anchors.margins: Tokens.padding.large
                spacing: 21

                CardTitle {
                    icon: "apps"
                    text: "Most used"
                    note: open.hovered ? "Open Drift" : root.day?.unlocks ? `${root.day.unlocks} unlocks` : ""

                    SmallButton {
                        id: open

                        icon: "open_in_new"
                        onClicked: {
                            Quickshell.execDetached(["sh", "-c", "gtk-launch drift || xdg-open http://127.0.0.1:8377"]);
                            if (root.screenState)
                                root.screenState.dashboard = false;
                        }
                    }
                }

                Repeater {
                    model: 6

                    AppRow {
                        id: row

                        required property int index

                        Layout.fillWidth: true
                        visible: index < root.apps.length
                        app: root.apps[index] ?? ({
                                name: "",
                                device: "",
                                seconds: 0
                            })
                        share: root.shown ? app.seconds / Math.max(1, root.apps[0]?.seconds ?? 1) : 0
                        colour: root.hue(app.name)
                        picked: root.picked && root.picked === app.name
                        faded: root.lit && root.lit !== app.name && !(root.lit === root.parts[3].name && index > 2)
                        onHoveredChanged: {
                            if (hovered)
                                root.pointed = app.name;
                            else if (root.pointed === app.name)
                                root.pointed = "";
                        }
                        onClicked: root.pick(app.name)
                    }
                }
            }

            Notice {
                anchors.centerIn: parent
                visible: root.day && !root.apps.length
                icon: root.unknown ? "history_toggle_off" : "bedtime"
                title: root.noPhone ? "No mobile connected" : root.unknown ? "Not recorded yet" : root.back === 0 ? "Nothing yet today" : "Nothing on this day"
                text: root.noPhone ? "Open Drift, go to Settings\nand choose Connect phone." : root.unknown ? `Drift was not on the ${root.device === "phone" ? "mobile" : "laptop"} on this day.` : ""
            }
        }

        ColumnLayout {
            Layout.preferredWidth: 410
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: Tokens.spacing.medium

            WeekCard {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.preferredHeight: 236
                back: root.back
                app: root.picked
                accent: root.accent
                quiet: root.quiet
                onPicked: back => root.back = back
                onClosed: root.picked = ""
            }

            HourCard {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.preferredHeight: 176
                hours: (root.picked ? root.hoursOf(root.picked) : root.day?.hours) ?? []
                layers: root.parts.map((p, i) => ({
                            hours: i === 3 ? null : root.picked ? (i === 0 ? root.hoursOf(root.picked) : null) : root.hoursOf(p.name),
                            colour: root.picked && i === 0 ? root.accent : p.colour
                        }))
                lit: root.picked ? -1 : ring.litPiece
                now: root.back === 0 ? new Date(ScreenTime.now * 1000).getHours() : 24
            }
        }
    }

    // The panel slides in under a resting pointer, which should not light up everything that passes by.
    // Not a blocking HoverHandler: that hides the pointer from the shell too, and the panel closes again
    MouseArea {
        anchors.fill: parent
        visible: slide.running
        hoverEnabled: true
        acceptedButtons: Qt.NoButton

        Timer {
            id: slide

            interval: Tokens.anim.durations.expressiveFastSpatial
            running: true
        }
    }

    Notice {
        id: broken

        anchors.centerIn: parent
        visible: ScreenTime.failed && !ScreenTime.loaded
        icon: "hourglass_disabled"
        title: "No answer from Drift"
        text: "This tab shows what Drift records. If Drift is installed,\nrun \"drift glance\" in a terminal to see what is wrong.\nIf not, get it at github.com/harishxd/drift"
    }
}
