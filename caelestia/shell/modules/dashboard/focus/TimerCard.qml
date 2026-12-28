pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import Caelestia.Components
import Caelestia.Config
import qs.components
import qs.components.controls
import qs.services

StyledRect {
    id: root

    readonly property int seconds: Math.ceil(FocusTimer.left)
    readonly property color accent: FocusTimer.mode === "focus" ? Colours.palette.m3primary : Colours.palette.m3tertiary

    function two(n: int): string {
        return n < 10 ? `0${n}` : `${n}`;
    }

    color: Colours.tPalette.m3surfaceContainer
    radius: Tokens.rounding.extraLarge

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Tokens.padding.large
        spacing: Tokens.spacing.medium

        ButtonRow {
            Layout.fillWidth: true
            spacing: Tokens.spacing.extraSmall

            Mode {
                name: "focus"
                text: "Focus"
            }

            Mode {
                name: "short"
                text: "Break"
            }

            Mode {
                name: "long"
                text: "Long"
            }
        }

        CircularProgress {
            Layout.alignment: Qt.AlignHCenter
            Layout.fillHeight: true
            Layout.preferredWidth: height
            strokeWidth: 14
            fgColour: root.accent
            bgColour: Colours.palette.m3secondaryContainer
            value: FocusTimer.left / FocusTimer.length

            ColumnLayout {
                anchors.centerIn: parent
                spacing: 0

                StyledText {
                    Layout.alignment: Qt.AlignHCenter
                    text: `${root.two(Math.floor(root.seconds / 60))}:${root.two(root.seconds % 60)}`
                    font: Tokens.font.headline.builders.large.size(38).weight(Font.DemiBold).build()
                }

                StyledText {
                    Layout.alignment: Qt.AlignHCenter
                    text: FocusTimer.running ? `until ${new Date(FocusTimer.endsAt * 1000).toLocaleTimeString(Qt.locale(), Units.twelveHourClock ? "h:mm AP" : "hh:mm")}` : FocusTimer.begun ? "Paused" : "Ready"
                    color: Colours.palette.m3onSurfaceVariant
                    font: Tokens.font.body.small
                }
            }
        }

        RowLayout {
            Layout.alignment: Qt.AlignHCenter
            spacing: Tokens.spacing.small

            Small {
                icon: "replay"
                disabled: !FocusTimer.begun
                onClicked: FocusTimer.choose(FocusTimer.mode)
            }

            Small {
                icon: "remove"
                disabled: FocusTimer.left <= 300 || FocusTimer.length <= 300
                onClicked: FocusTimer.change(-5)
            }

            IconButton {
                isRound: true
                icon: FocusTimer.running ? "pause" : "play_arrow"
                font: Tokens.font.icon.large
                padding: Tokens.padding.medium
                onClicked: FocusTimer.toggle()
            }

            Small {
                icon: "add"
                disabled: FocusTimer.length >= 180 * 60
                onClicked: FocusTimer.change(5)
            }

            Small {
                icon: "skip_next"
                onClicked: FocusTimer.choose(FocusTimer.mode === "focus" ? "short" : "focus")
            }
        }
    }

    component Mode: TextButton {
        property string name

        fillWidth: true
        checked: FocusTimer.mode === name
        activeColour: root.accent
        activeOnColour: name === "focus" ? Colours.palette.m3onPrimary : Colours.palette.m3onTertiary
        inactiveColour: Colours.palette.m3secondaryContainer
        inactiveOnColour: Colours.palette.m3onSurface
        onClicked: {
            if (FocusTimer.mode !== name)
                FocusTimer.choose(name);
        }
    }

    component Small: IconButton {
        isRound: true
        type: IconButton.Tonal
        font: Tokens.font.icon.medium
    }
}
