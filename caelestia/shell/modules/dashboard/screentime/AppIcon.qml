import QtQuick
import Quickshell.Widgets
import Caelestia.Config
import qs.components
import qs.services

// The app's own icon, or its first letter if there is none.
Item {
    id: root

    property string name
    property real size: 36
    readonly property string source: ScreenTime.icons[name] ?? ""

    implicitWidth: size
    implicitHeight: size

    ClippingRectangle {
        anchors.fill: parent
        visible: image.status === Image.Ready
        radius: root.size * 0.28
        color: "transparent"

        Image {
            id: image

            anchors.fill: parent
            source: root.source
            sourceSize: Qt.size(root.size * 2, root.size * 2)
            fillMode: Image.PreserveAspectFit
            mipmap: true
        }
    }

    StyledRect {
        anchors.fill: parent
        visible: image.status !== Image.Ready
        radius: root.size * 0.28
        color: Colours.palette.m3secondaryContainer

        StyledText {
            anchors.centerIn: parent
            text: String.fromCodePoint(root.name.trim().codePointAt(0) || 63).toUpperCase()
            color: Colours.palette.m3onSecondaryContainer
            font: Tokens.font.title.builders.medium.size(root.size * 0.38).build()
        }
    }
}
