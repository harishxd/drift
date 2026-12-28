pragma ComponentBehavior: Bound

import "../screentime"
import QtQuick
import QtQuick.Layouts
import Caelestia.Config
import qs.components
import qs.services

// What Drift counts as distracting, today and on the days before, and the finished focus rounds.
StyledRect {
    id: root

    readonly property int limit: ScreenTime.driftLimit
    readonly property int used: week[week.length - 1]?.drift ?? 0
    readonly property bool over: limit > 0 && used > limit
    readonly property color accent: over ? Colours.palette.m3error : Colours.palette.m3primary
    readonly property var week: ScreenTime.views.both?.days ?? []
    readonly property real biggest: Math.max(limit, 600, ...week.map(d => d.drift ?? 0))
    property bool open

    Component.onCompleted: open = true

    color: Colours.tPalette.m3surfaceContainer
    radius: Tokens.rounding.extraLarge

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Tokens.padding.large
        spacing: Tokens.spacing.small

        CardTitle {
            icon: "mobile_off"
            text: "Distracted"
            note: "Today"
        }

        BigTime {
            seconds: root.used
            unknown: !ScreenTime.loaded
            colour: root.over ? Colours.palette.m3error : Colours.palette.m3onSurface
        }

        StyledText {
            text: !ScreenTime.loaded || !root.limit ? " " : root.over ? `${ScreenTime.format(root.used - root.limit)} over your limit of ${ScreenTime.format(root.limit)}` : `${ScreenTime.format(root.limit - root.used)} left of ${ScreenTime.format(root.limit)}`
            color: Colours.palette.m3onSurfaceVariant
            font: Tokens.font.body.small
        }

        Item {
            id: plot

            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.topMargin: Tokens.spacing.medium

            StyledRect {
                visible: root.limit > 0
                width: parent.width
                implicitHeight: 1
                y: Math.round(parent.height * (1 - root.limit / root.biggest))
                color: Colours.palette.m3outline
            }

            RowLayout {
                anchors.fill: parent
                spacing: 0

                Repeater {
                    model: 7

                    Item {
                        id: column

                        required property int index
                        readonly property int time: root.week[index]?.drift ?? 0

                        Layout.fillWidth: true
                        Layout.fillHeight: true

                        StyledRect {
                            anchors.horizontalCenter: parent.horizontalCenter
                            anchors.bottom: parent.bottom
                            implicitWidth: 20
                            implicitHeight: root.open ? Math.max(6, plot.height * column.time / root.biggest) : 6
                            radius: Math.min(width / 2, Tokens.rounding.small)
                            color: column.index === 6 ? root.accent : Colours.palette.m3secondaryContainer

                            Behavior on implicitHeight {
                                Anim {}
                            }
                        }
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 0

            Repeater {
                model: 7

                StyledText {
                    required property int index
                    readonly property var day: root.week[index] ?? null

                    Layout.fillWidth: true
                    Layout.preferredWidth: 1
                    horizontalAlignment: Text.AlignHCenter
                    text: day ? new Date(day.start * 1000).toLocaleDateString(Qt.locale(), "ddd").slice(0, 1) : ""
                    color: index === 6 ? root.accent : Colours.palette.m3onSurfaceVariant
                    font: Tokens.font.label.medium
                }
            }
        }

        RowLayout {
            Layout.topMargin: Tokens.spacing.small
            spacing: Tokens.spacing.small

            MaterialIcon {
                text: "timer"
                color: Colours.palette.m3primary
                fontStyle: Tokens.font.icon.small
            }

            StyledText {
                text: FocusTimer.rounds ? `${FocusTimer.rounds} focus round${FocusTimer.rounds > 1 ? "s" : ""}, ${ScreenTime.format(FocusTimer.focused)}` : "No focus round yet today"
                color: Colours.palette.m3onSurfaceVariant
                font: Tokens.font.body.small
            }
        }
    }
}
