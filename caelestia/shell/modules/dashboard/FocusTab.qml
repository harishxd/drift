pragma ComponentBehavior: Bound

import "focus"
import QtQuick
import QtQuick.Layouts
import Caelestia.Config
import qs.components
import qs.components.misc
import qs.services

// A focus timer, a to-do list that is a note, and the distracting time of today.
Item {
    id: root

    property ScreenState screenState

    implicitWidth: 1040
    implicitHeight: 400

    Ref {
        service: ScreenTime
    }

    RowLayout {
        anchors.fill: parent
        spacing: Tokens.spacing.medium

        TimerCard {
            Layout.preferredWidth: 310
            Layout.fillHeight: true
        }

        TaskCard {
            Layout.fillWidth: true
            Layout.fillHeight: true
            screenState: root.screenState
        }

        DistractedCard {
            Layout.preferredWidth: 280
            Layout.fillHeight: true
        }
    }
}
