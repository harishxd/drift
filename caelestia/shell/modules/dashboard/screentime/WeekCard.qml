pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import QtQuick.Shapes
import Caelestia.Config
import qs.components
import qs.services

// The last 7 days, all together or one app. Click a day to see it.
StyledRect {
    id: root

    property int back // Selected day, counted back from today
    property string app // Only this app, if set
    property color accent: Colours.palette.m3primary
    property color quiet: Colours.palette.m3secondaryContainer
    property bool open // The bars grow when the panel opens
    property int pointed: -1 // The day under the pointer, from the left
    readonly property int told: pointed >= 0 ? pointed : 6 - back // Only one time is shown, or two could touch
    readonly property int inset: 7 // Room for the time over the first and last bar
    readonly property var times: ScreenTime.days.map(d => app && d.total !== null ? d.apps.find(a => a.name === app)?.seconds ?? 0 : d.total)
    readonly property real biggest: Math.max(app ? 600 : 3600, ...times)
    readonly property real average: {
        if (!app)
            return ScreenTime.average;
        const past = times.slice(0, -1).filter(t => t !== null); // Today is not over
        return past.length ? past.reduce((s, t) => s + t, 0) / past.length : times[times.length - 1] ?? 0;
    }

    signal picked(back: int)
    signal closed

    Component.onCompleted: open = true

    color: Colours.tPalette.m3surfaceContainer
    radius: Tokens.rounding.extraLarge

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Tokens.padding.large
        spacing: Tokens.spacing.small

        CardTitle {
            icon: "calendar_view_week"
            app: root.app
            text: root.app || "Last 7 days"
            note: root.average ? `Average ${ScreenTime.format(root.average)}` : ""

            SmallButton {
                visible: root.app
                icon: "close"
                onClicked: root.closed()
            }
        }

        Item {
            id: plot

            readonly property real room: height - 24 // Space above the bars for the time
            // The average line, with a gap if the time is in the way
            readonly property var dashes: {
                const y = Math.round(height - room * root.average / root.biggest) + 0.5;
                const day = columns.count === 7 ? columns.itemAt(root.told) : null;
                const text = height - (day?.tall ?? 0) - 3; // Where the time ends, just above the bar
                const middle = root.inset + (root.told + 0.5) * (width - root.inset * 2) / 7;
                const half = (day?.textWidth ?? 0) / 2 + 5;
                const inWay = day && y < text + 1 && y > text - day.textHeight;
                const parts = inWay ? [[0, middle - half], [middle + half, width]] : [[0, width]];
                return parts.filter(p => p[1] - p[0] > 4).map(p => p.map(x => Qt.point(x, y)));
            }

            Layout.fillWidth: true
            Layout.fillHeight: true

            Shape {
                anchors.fill: parent
                visible: root.average > 0
                preferredRendererType: Shape.CurveRenderer
                opacity: 0.6

                ShapePath {
                    strokeColor: Colours.palette.m3outline
                    strokeWidth: 1
                    fillColor: "transparent"
                    strokeStyle: ShapePath.DashLine
                    dashPattern: [4, 5]

                    PathMultiline {
                        paths: plot.dashes
                    }
                }
            }

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: root.inset
                anchors.rightMargin: root.inset
                spacing: 0

                Repeater {
                    id: columns

                    model: 7

                    Item {
                        id: column

                        required property int index
                        readonly property int back: 6 - index
                        readonly property var time: root.times[index] ?? null
                        readonly property bool current: root.back === back
                        readonly property real tall: Math.max(8, plot.room * time / root.biggest)
                        readonly property real textWidth: label.implicitWidth
                        readonly property real textHeight: label.implicitHeight

                        Layout.fillWidth: true
                        Layout.fillHeight: true

                        StyledRect {
                            id: bar

                            anchors.horizontalCenter: parent.horizontalCenter
                            anchors.bottom: parent.bottom
                            implicitWidth: 34
                            implicitHeight: root.open ? column.tall : 8
                            radius: Math.min(width / 2, Tokens.rounding.medium)
                            color: column.current ? root.accent : root.pointed === column.index ? Colours.palette.m3secondary : root.quiet
                            opacity: column.time === null ? 0.4 : 1 // Not recorded is not the same as not used

                            Behavior on implicitHeight {
                                Anim {}
                            }
                        }

                        StyledText {
                            id: label

                            anchors.horizontalCenter: parent.horizontalCenter
                            anchors.bottom: bar.top
                            anchors.bottomMargin: 3
                            text: ScreenTime.loaded ? ScreenTime.format(column.time) : ""
                            color: column.current ? root.accent : Colours.palette.m3onSurface
                            font: Tokens.font.label.medium
                            opacity: root.told === column.index ? 1 : 0

                            Behavior on opacity {
                                Anim {
                                    type: Anim.DefaultEffects
                                }
                            }
                        }

                        MouseArea {
                            anchors.fill: parent
                            anchors.bottomMargin: -26
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: root.picked(column.back)
                            onContainsMouseChanged: {
                                if (containsMouse)
                                    root.pointed = column.index;
                                else if (root.pointed === column.index)
                                    root.pointed = -1;
                            }
                        }
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.leftMargin: root.inset
            Layout.rightMargin: root.inset
            spacing: 0

            Repeater {
                model: 7

                StyledText {
                    required property int index
                    readonly property var day: ScreenTime.days[ScreenTime.days.length - 7 + index] ?? null
                    readonly property bool current: root.back === 6 - index

                    Layout.fillWidth: true
                    Layout.preferredWidth: 1
                    horizontalAlignment: Text.AlignHCenter
                    text: !day ? "" : index === 6 ? "Today" : new Date(day.start * 1000).toLocaleDateString(Qt.locale(), "ddd")
                    color: current ? root.accent : Colours.palette.m3onSurfaceVariant
                    font: Tokens.font.label.builders.medium.weight(current ? Font.DemiBold : Font.Normal).build()
                }
            }
        }
    }
}
