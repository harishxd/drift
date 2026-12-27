import QtQuick
import QtQuick.Layouts
import M3Shapes
import Caelestia.Config
import qs.components
import qs.services

// Says why there is nothing to see.
ColumnLayout {
    id: root

    property string icon
    property string title
    property string text

    spacing: Tokens.spacing.extraSmall

    MaterialShape {
        Layout.alignment: Qt.AlignHCenter
        Layout.bottomMargin: Tokens.spacing.small
        implicitSize: 72
        shape: MaterialShape.Cookie9Sided
        color: Colours.palette.m3secondaryContainer

        MaterialIcon {
            anchors.centerIn: parent
            text: root.icon
            color: Colours.palette.m3onSecondaryContainer
            fontStyle: Tokens.font.icon.large
        }
    }

    StyledText {
        Layout.alignment: Qt.AlignHCenter
        text: root.title
        font: Tokens.font.title.medium
    }

    StyledText {
        Layout.alignment: Qt.AlignHCenter
        visible: text
        text: root.text
        color: Colours.palette.m3onSurfaceVariant
        font: Tokens.font.body.small
        horizontalAlignment: Text.AlignHCenter
    }
}
