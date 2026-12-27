import QtQuick
import QtQuick.Layouts
import Caelestia.Config
import qs.components
import qs.components.controls
import qs.services

// One app: icon, name, which device, time, and a bar against the biggest app.
Item {
    id: root

    required property var app // { name, device, seconds }
    required property real share
    required property color colour
    property bool picked
    property bool faded
    readonly property alias hovered: mouse.containsMouse

    signal clicked

    implicitHeight: 42
    opacity: faded ? 0.45 : 1

    StateLayer {
        id: mouse

        anchors.margins: -11 // Half the space between two rows
        radius: Tokens.rounding.large
        manualHoverOverride: root.picked
        onClicked: root.clicked()
    }

    AppIcon {
        id: icon

        anchors.left: parent.left
        anchors.verticalCenter: parent.verticalCenter
        name: root.app.name
        size: 40
    }

    ColumnLayout {
        anchors.left: icon.right
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        anchors.leftMargin: Tokens.spacing.medium
        spacing: Tokens.spacing.extraSmall

        RowLayout {
            Layout.fillWidth: true
            spacing: Tokens.spacing.extraSmall

            StyledText {
                Layout.fillWidth: true
                text: root.app.name
                font: Tokens.font.body.builders.small.weight(Font.Medium).build()
                elide: Text.ElideRight
            }

            MaterialIcon {
                visible: ScreenTime.device === "both"
                text: root.app.device === "both" ? "devices" : root.app.device === "phone" ? "smartphone" : "laptop_windows"
                color: Colours.palette.m3outline
                fontStyle: Tokens.font.icon.builders.small.scale(0.85).build()
            }

            StyledText {
                Layout.minimumWidth: 58
                horizontalAlignment: Text.AlignRight
                text: ScreenTime.format(root.app.seconds)
                font: Tokens.font.body.builders.small.weight(Font.DemiBold).build()
            }
        }

        StyledProgressBar {
            Layout.fillWidth: true
            implicitHeight: 6
            value: root.share
            fgColour: root.colour
        }
    }

    Behavior on opacity {
        Anim {
            type: Anim.DefaultEffects
        }
    }
}
