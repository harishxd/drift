import QtQuick
import QtQuick.Layouts
import Caelestia.Config
import qs.components
import qs.services

// An icon with a number and its name. Several of them share a row evenly.
Item {
    id: root

    property string icon
    property string label
    property string value

    Layout.fillWidth: true
    Layout.preferredWidth: 1
    implicitHeight: row.implicitHeight

    RowLayout {
        id: row

        anchors.centerIn: parent
        spacing: Tokens.spacing.small

        MaterialIcon {
            text: root.icon
            color: Colours.palette.m3onSurfaceVariant
            fontStyle: Tokens.font.icon.medium
        }

        ColumnLayout {
            spacing: 0

            StyledText {
                text: root.value
                font: Tokens.font.body.builders.small.weight(Font.DemiBold).build()
            }

            StyledText {
                text: root.label
                color: Colours.palette.m3onSurfaceVariant
                font: Tokens.font.label.small
            }
        }
    }
}
