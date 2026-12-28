pragma ComponentBehavior: Bound

import QtQuick
import qs.components
import qs.components.filedialog

// Loads the Dashboard with the to-do list by itself. If a new version of the shell ever breaks it, the normal one is shown.
Loader {
    id: root

    required property ScreenState screenState
    required property FileDialog facePicker

    source: "TaskDash.qml"
    onStatusChanged: {
        if (status === Loader.Error)
            sourceComponent = normal;
    }

    Component {
        id: normal

        Dash {
            screenState: root.screenState
            facePicker: root.facePicker
        }
    }
}
