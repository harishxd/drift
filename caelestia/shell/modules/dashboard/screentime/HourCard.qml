pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import Caelestia.Config
import Caelestia.I18n
import qs.components
import qs.services

// When it happened, in the colours of the ring. A full bar is a full hour.
StyledRect {
    id: root

    property var hours: [] // Seconds of use in each hour
    property var layers: [] // Always 4, bottom first: { hours, colour }. The last one is the rest
    property int lit: -1 // The layer to point out
    property int now: 24 // The hour it is, if this is today
    property int hovered: -1

    readonly property color quiet: layers[3]?.colour ?? Colours.palette.m3secondaryContainer
    readonly property int barWidth: 10
    readonly property real step: (plot.width - barWidth) / 23
    readonly property int busiest: hours.reduce((best, h, i) => h > (hours[best] ?? 0) ? i : best, 0)

    // Each bar has 4 pieces, given as [from, to] with 1 as a full hour. One animation moves all of
    // them, because one for each piece makes the panel slow to open.
    readonly property var goal: {
        const all = [];
        for (let h = 0; h < 24; h++) {
            const used = hours[h] ?? 0;
            const own = layers.map(l => l.hours?.[h] ?? 0);
            const sum = own.reduce((s, t) => s + t, 0);
            // Two apps at the same moment count once in the hour, so they can add up to more
            const fit = sum > used ? used / sum : 1;
            let at = 0;
            for (let i = 0; i < 4; i++) {
                const size = (i === 3 ? Math.max(0, used - sum) : (own[i] ?? 0) * fit) / 3600;
                all.push([at, size < 0.045 ? at : at + size]); // Without slivers too thin to see
                at = all[all.length - 1][1];
            }
        }
        return all;
    }
    property var before: []
    property var after: []
    property real moved: 1
    property real dimmed: lit >= 0 ? 1 : 0
    property real focused: hovered >= 0 ? 1 : 0
    property int lastLit
    property int lastHovered

    function clock(hour: int): string {
        return Units.twelveHourClock ? `${hour % 12 || 12} ${hour < 12 ? "AM" : "PM"}` : `${String(hour).padStart(2, "0")}:00`;
    }

    function between(i: int, end: int): real {
        const to = after[i]?.[end] ?? 0;
        const from = before[i]?.[end] ?? 0;
        return from + (to - from) * moved;
    }

    function move(): void {
        before = goal.map((_, i) => [between(i, 0), between(i, 1)]);
        moved = 0;
        after = goal;
        mover.restart();
    }

    onGoalChanged: move()
    onLitChanged: if (lit >= 0)
        lastLit = lit
    onHoveredChanged: if (hovered >= 0)
        lastHovered = hovered

    color: Colours.tPalette.m3surfaceContainer
    radius: Tokens.rounding.extraLarge

    Anim {
        id: mover

        target: root
        property: "moved"
        from: 0
        to: 1
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Tokens.padding.large
        spacing: Tokens.spacing.small

        CardTitle {
            icon: "schedule"
            text: "By hour"
            note: root.hovered >= 0 ? `${root.clock(root.hovered)}: ${ScreenTime.format(root.hours[root.hovered] ?? 0)}` : root.hours[root.busiest] ? `Most at ${root.clock(root.busiest)}` : ""
        }

        Item {
            id: plot

            Layout.fillWidth: true
            Layout.fillHeight: true

            Repeater {
                model: 24

                // An hour without use is a dot
                Rectangle {
                    required property int index

                    x: Math.round(index * root.step)
                    y: plot.height - 4
                    width: root.barWidth
                    height: 4
                    radius: 2
                    color: root.quiet
                    opacity: (root.after[index * 4 + 3]?.[1] ?? 0) > 0 ? 0 : index > root.now ? 0.35 : 0.8
                }
            }

            Repeater {
                model: 96

                Rectangle {
                    required property int index
                    readonly property int hour: index >> 2
                    readonly property int level: index & 3
                    readonly property var piece: root.after[index] ?? [0, 0]
                    readonly property bool lowest: piece[0] === 0
                    readonly property bool highest: piece[1] >= (root.after[index | 3]?.[1] ?? 0)
                    readonly property real from: root.between(index, 0) * plot.height + (lowest ? 0 : 1)
                    readonly property real to: root.between(index, 1) * plot.height - (highest ? 0 : 1)
                    readonly property real round: Math.min(width, height) / 2

                    x: Math.round(hour * root.step)
                    y: plot.height - to
                    width: root.barWidth
                    height: Math.max(0, to - from)
                    visible: height > 0.5
                    topLeftRadius: highest ? round : 1.5
                    topRightRadius: highest ? round : 1.5
                    bottomLeftRadius: lowest ? round : 1.5
                    bottomRightRadius: lowest ? round : 1.5
                    color: root.layers[level]?.colour ?? root.quiet
                    opacity: (level === root.lastLit ? 1 : 1 - 0.7 * root.dimmed) * (hour === root.lastHovered ? 1 : 1 - 0.5 * root.focused)
                }
            }
        }

        Item {
            Layout.fillWidth: true
            implicitHeight: midnight.implicitHeight

            Repeater {
                model: [6, 12, 18]

                StyledText {
                    required property int modelData

                    x: Math.round(modelData * root.step + (root.barWidth - width) / 2)
                    text: root.clock(modelData)
                    color: Colours.palette.m3onSurfaceVariant
                    font: Tokens.font.label.small
                }
            }

            StyledText {
                id: midnight

                text: root.clock(0)
                color: Colours.palette.m3onSurfaceVariant
                font: Tokens.font.label.small
            }
        }
    }

    HoverHandler {
        onPointChanged: {
            const i = Math.floor((point.position.x - plot.parent.x + (root.step - root.barWidth) / 2) / root.step);
            root.hovered = hovered && i >= 0 && i < 24 ? i : -1;
        }
        onHoveredChanged: {
            if (!hovered)
                root.hovered = -1;
        }
    }

    Behavior on dimmed {
        Anim {
            type: Anim.DefaultEffects
        }
    }

    Behavior on focused {
        Anim {
            type: Anim.DefaultEffects
        }
    }
}
