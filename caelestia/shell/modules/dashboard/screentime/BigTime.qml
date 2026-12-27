import QtQuick
import Caelestia.Config
import qs.components
import qs.services

// 5h 12m, with small units.
Row {
    id: root

    property real seconds
    property bool unknown
    property color colour: Colours.palette.m3onSurface
    property real size: 38

    readonly property int minutes: Math.round(seconds / 60)
    readonly property bool long: minutes >= 60

    spacing: 1

    Number {
        visible: root.long
        text: Math.floor(root.minutes / 60)
    }

    Unit {
        visible: root.long
        text: "h"
    }

    Item {
        visible: root.long && root.minutes % 60
        implicitWidth: root.size * 0.18
        implicitHeight: 1
    }

    Number {
        id: last

        visible: !root.long || root.minutes % 60
        text: root.unknown ? "–" : root.seconds > 0 && !root.minutes ? "<1" : root.minutes % 60
    }

    Unit {
        visible: last.visible && !root.unknown
        text: "m"
    }

    component Number: StyledText {
        color: root.colour
        font: Tokens.font.headline.builders.large.size(root.size).weight(Font.DemiBold).build()
    }

    component Unit: StyledText {
        anchors.baseline: last.baseline
        color: Colours.palette.m3onSurfaceVariant
        font: Tokens.font.headline.builders.large.size(root.size * 0.5).weight(Font.Medium).build()
    }
}
