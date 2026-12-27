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

    function clock(hour: int): string {
        return Units.twelveHourClock ? `${hour % 12 || 12} ${hour < 12 ? "AM" : "PM"}` : `${String(hour).padStart(2, "0")}:00`;
    }

    color: Colours.tPalette.m3surfaceContainer
    radius: Tokens.rounding.extraLarge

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

                Item {
                    id: bar

                    required property int index
                    readonly property real used: root.hours[index] ?? 0
                    // From the bottom up: [from, to] in pixels, without slivers too thin to see
                    readonly property var pieces: {
                        const px = plot.height / 3600;
                        const own = root.layers.map(l => l.hours?.[index] ?? 0);
                        const sum = own.reduce((s, t) => s + t, 0);
                        // Two apps at the same moment count once in the hour, so they can add up to more
                        const fit = sum > used ? used / sum : 1;
                        let at = 0;
                        const out = own.map((t, i) => {
                            const size = (i === 3 ? Math.max(0, used - sum) : t * fit) * px;
                            const piece = [at, size < 4 ? at : at + size];
                            at = piece[1];
                            return piece;
                        });
                        return out;
                    }
                    readonly property real tip: pieces[3]?.[1] ?? 0

                    x: Math.round(index * root.step)
                    width: root.barWidth
                    height: plot.height
                    opacity: root.hovered >= 0 && root.hovered !== index ? 0.5 : 1

                    StyledRect {
                        anchors.bottom: parent.bottom
                        implicitWidth: parent.width
                        implicitHeight: 4
                        radius: 2
                        color: root.quiet
                        opacity: bar.tip >= 4 ? 0 : bar.index > root.now ? 0.35 : 0.8
                    }

                    Repeater {
                        model: 4

                        StyledRect {
                            required property int index
                            readonly property var piece: bar.pieces[index] ?? [0, 0]
                            readonly property bool lowest: piece[0] === 0
                            readonly property bool highest: piece[1] >= bar.tip
                            property real from: piece[0] + (lowest ? 0 : 1)
                            property real to: Math.max(from, piece[1] - (highest ? 0 : 1))

                            y: bar.height - to
                            implicitWidth: bar.width
                            implicitHeight: to - from
                            radius: 1.5
                            topLeftRadius: highest ? Math.min(width, height) / 2 : 1.5
                            topRightRadius: topLeftRadius
                            bottomLeftRadius: lowest ? Math.min(width, height) / 2 : 1.5
                            bottomRightRadius: bottomLeftRadius
                            color: root.layers[index]?.colour ?? root.quiet
                            opacity: bar.tip < 4 || to - from < 1 ? 0 : root.lit >= 0 && root.lit !== index ? 0.3 : 1

                            Behavior on from {
                                Anim {}
                            }

                            Behavior on to {
                                Anim {}
                            }

                            Behavior on opacity {
                                Anim {
                                    type: Anim.DefaultEffects
                                }
                            }
                        }
                    }

                    Behavior on opacity {
                        Anim {
                            type: Anim.DefaultEffects
                        }
                    }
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
}
