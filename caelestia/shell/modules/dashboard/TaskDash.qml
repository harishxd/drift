import "dash"
import QtQuick.Layouts
import Caelestia.Config
import qs.components
import qs.components.filedialog
import qs.services

// Caelestia's Dashboard with a to-do list, in the place of the weather and the three meters that Performance has too.
GridLayout {
    id: root

    readonly property ScreenState screenState: parent?.screenState ?? null // From the loader
    readonly property FileDialog facePicker: parent?.facePicker ?? null

    rowSpacing: Tokens.spacing.medium
    columnSpacing: Tokens.spacing.medium

    Card {
        Layout.columnSpan: 2
        Layout.preferredWidth: 470
        Layout.preferredHeight: 118
        radius: Tokens.rounding.extraLarge

        User {
            screenState: root.screenState
            facePicker: root.facePicker
        }
    }

    TaskCard {
        Layout.row: 0
        Layout.column: 2
        Layout.rowSpan: 2
        Layout.preferredWidth: 330
        Layout.fillHeight: true
        screenState: root.screenState
    }

    Card {
        Layout.row: 0
        Layout.column: 3
        Layout.rowSpan: 2
        Layout.preferredWidth: media.implicitWidth
        Layout.fillHeight: true
        radius: Tokens.rounding.extraLarge * 2

        Media {
            id: media
        }
    }

    Card {
        Layout.row: 1
        Layout.column: 0
        Layout.preferredWidth: dateTime.implicitWidth
        Layout.fillHeight: true
        radius: Tokens.rounding.large

        DateTime {
            id: dateTime
        }
    }

    Card {
        Layout.row: 1
        Layout.column: 1
        Layout.fillWidth: true
        Layout.preferredHeight: calendar.implicitHeight
        radius: Tokens.rounding.extraLarge

        Calendar {
            id: calendar

            screenState: root.screenState
        }
    }

    component Card: StyledRect {
        color: Colours.tPalette.m3surfaceContainer
    }
}
