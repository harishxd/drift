pragma ComponentBehavior: Bound

import "../screentime"
import QtQuick
import QtQuick.Layouts
import Quickshell
import Caelestia.Config
import qs.components
import qs.components.containers
import qs.components.controls
import qs.services

StyledRect {
    id: root

    property ScreenState screenState
    readonly property int open: FocusTimer.tasks.filter(t => !t.done).length

    color: Colours.tPalette.m3surfaceContainer
    radius: Tokens.rounding.extraLarge

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Tokens.padding.large
        spacing: Tokens.spacing.medium

        CardTitle {
            icon: "checklist"
            text: "To do"
            note: note.hovered ? "Open the note" : !FocusTimer.tasks.length ? "" : root.open ? `${root.open} left` : "All done"

            SmallButton {
                id: note

                icon: "open_in_new"
                onClicked: {
                    FocusTimer.openList();
                    if (root.screenState)
                        root.screenState.dashboard = false;
                }
            }
        }

        StyledRect {
            Layout.fillWidth: true
            implicitHeight: 42
            radius: Tokens.rounding.full
            color: Colours.palette.m3secondaryContainer

            TextFieldBase {
                id: field

                property bool had

                anchors.fill: parent
                leftPadding: Tokens.padding.large
                rightPadding: Tokens.padding.large
                topPadding: 0
                bottomPadding: 0
                placeholderText: "Add a task, then press Enter"
                text: FocusTimer.draft
                onTextEdited: FocusTimer.draft = text
                onPressed: {
                    FocusTimer.typingOn = root.screenState;
                    forceActiveFocus();
                }
                onActiveFocusChanged: {
                    if (activeFocus)
                        had = true;
                    else if (had)
                        stop();
                }
                onAccepted: {
                    if (FocusTimer.add(text)) {
                        FocusTimer.draft = "";
                        text = "";
                    }
                }
                Keys.onEscapePressed: {
                    focus = false;
                    stop();
                }
                Component.onDestruction: stop()

                function stop(): void {
                    had = false;
                    if (FocusTimer.typingOn === root.screenState)
                        FocusTimer.typingOn = null;
                }

                HoverHandler {
                    cursorShape: Qt.IBeamCursor
                }

                StyledText {
                    anchors.verticalCenter: parent.verticalCenter
                    x: field.leftPadding
                    visible: !field.text
                    text: field.placeholderText
                    color: Colours.palette.m3onSurfaceVariant
                    font: Tokens.font.body.small
                }
            }
        }

        VerticalFadeListView {
            id: list

            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            fadeAmount: 0.08
            spacing: 2
            model: ScriptModel {
                values: [...FocusTimer.tasks.filter(t => !t.done), ...FocusTimer.tasks.filter(t => t.done).reverse()]
            }

            delegate: StyledRect {
                id: row

                required property var modelData

                width: list.width
                implicitHeight: Math.max(40, words.implicitHeight + 14)
                radius: Tokens.rounding.medium
                color: "transparent"

                StateLayer {
                    radius: row.radius
                    onClicked: FocusTimer.edit(row.modelData, false)
                }

                HoverHandler {
                    id: over
                }

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: Tokens.padding.small
                    anchors.rightMargin: Tokens.padding.small
                    spacing: Tokens.spacing.medium

                    MaterialIcon {
                        text: row.modelData.done ? "check_circle" : "radio_button_unchecked"
                        fill: row.modelData.done ? 1 : 0
                        color: row.modelData.done ? Colours.palette.m3primary : Colours.palette.m3onSurfaceVariant
                        fontStyle: Tokens.font.icon.medium
                    }

                    StyledText {
                        id: words

                        Layout.fillWidth: true
                        text: row.modelData.text
                        textFormat: Text.PlainText
                        wrapMode: Text.Wrap
                        maximumLineCount: 2
                        elide: Text.ElideRight
                        opacity: row.modelData.done ? 0.55 : 1
                        font.family: Tokens.font.body.small.family
                        font.pointSize: Tokens.font.body.small.pointSize
                        font.strikeout: row.modelData.done
                    }

                    IconButton {
                        isRound: true
                        opacity: over.hovered ? 1 : 0
                        icon: "close"
                        type: IconButton.Text
                        font: Tokens.font.icon.small
                        padding: Tokens.padding.small
                        onClicked: FocusTimer.edit(row.modelData, true)
                    }
                }
            }
        }
    }

    Notice {
        anchors.centerIn: parent
        anchors.verticalCenterOffset: 40
        visible: !FocusTimer.tasks.length
        icon: FocusTimer.listFailed ? "error" : "task_alt"
        title: FocusTimer.listFailed ? "The note could not be read" : "Nothing to do"
        text: FocusTimer.listFailed ? FocusTimer.listPath : "Write down what this round is for."
    }
}
