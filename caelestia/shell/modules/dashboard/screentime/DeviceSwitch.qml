pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import Caelestia.Components
import Caelestia.Config
import qs.components
import qs.components.controls
import qs.services

// Both, Mobile or Laptop, each with its time on the shown day. The whole tab follows the choice.
ButtonRow {
    id: root

    property var day // { total, phone, laptop }

    signal chosen(device: string)

    spacing: Tokens.spacing.extraSmall

    Choice {
        device: "both"
        icon: "devices"
        name: "Both"
        seconds: root.day?.total
    }

    Choice {
        device: "phone"
        icon: "smartphone"
        name: "Mobile"
        seconds: root.day?.phone
    }

    Choice {
        device: "laptop"
        icon: "laptop_windows"
        name: "Laptop"
        seconds: root.day?.laptop
    }

    component Choice: ButtonBase {
        id: choice

        property string device
        property string icon
        property string name
        property var seconds

        fillWidth: true
        implicitWidth: 100
        implicitHeight: 46
        checked: ScreenTime.device === device
        activeColour: Colours.palette.m3primary
        activeOnColour: Colours.palette.m3onPrimary
        inactiveColour: Colours.palette.m3secondaryContainer
        inactiveOnColour: Colours.palette.m3onSurface
        onClicked: root.chosen(device)

        RowLayout {
            anchors.centerIn: parent
            spacing: 6

            MaterialIcon {
                text: choice.icon
                color: choice.onColour
                fill: choice.checked ? 1 : 0
                fontStyle: Tokens.font.icon.small
            }

            ColumnLayout {
                Layout.topMargin: 2
                spacing: -1

                StyledText {
                    text: choice.name
                    color: choice.onColour
                    font: Tokens.font.body.builders.small.weight(Font.DemiBold).build()
                }

                StyledText {
                    text: ScreenTime.loaded ? ScreenTime.format(choice.seconds) : " "
                    color: choice.checked ? choice.onColour : Colours.palette.m3onSurfaceVariant
                    font: Tokens.font.label.small
                }
            }
        }
    }
}
