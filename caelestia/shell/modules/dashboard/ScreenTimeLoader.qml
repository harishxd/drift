import QtQuick

// Loads the tab by itself. If a new version of the shell ever breaks the tab, only the tab is
// missing and the rest of the desktop still starts.
Loader {
    id: root

    property var screenState

    source: "ScreenTimeTab.qml"
    onLoaded: {
        if (status === Loader.Ready && item.hasOwnProperty("screenState"))
            item.screenState = screenState;
    }
    onStatusChanged: {
        if (status === Loader.Error)
            sourceComponent = broken;
    }

    Component {
        id: broken

        Item {
            implicitWidth: 854
            implicitHeight: 200

            Text {
                anchors.centerIn: parent
                text: "The screen time tab does not fit this version of Caelestia.\nGet the newest Drift and install the tab again."
                color: "#8c8c96"
                font.pointSize: 12
                horizontalAlignment: Text.AlignHCenter
            }
        }
    }
}
