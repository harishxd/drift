import QtQuick
import QtQuick.Layouts
import Caelestia.Config
import qs.components
import qs.services

RowLayout {
    id: root

    property string icon
    property string app // Shows this app's icon instead
    property string text
    property string note

    Layout.fillWidth: true
    spacing: Tokens.spacing.small

    AppIcon {
        visible: root.app
        name: root.app
        size: 24
    }

    MaterialIcon {
        visible: !root.app
        text: root.icon
        color: Colours.palette.m3primary
        fontStyle: Tokens.font.icon.medium
    }

    StyledText {
        Layout.fillWidth: true
        text: root.text
        font: Tokens.font.title.medium
    }

    StyledText {
        text: root.note
        color: Colours.palette.m3onSurfaceVariant
        font: Tokens.font.body.small
    }
}
