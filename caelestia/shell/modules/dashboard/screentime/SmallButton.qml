import QtQuick
import QtQuick.Layouts
import Caelestia.Config
import qs.components.controls

// A round button at the end of a card's title, without making the title taller.
IconButton {
    Layout.topMargin: -Tokens.padding.small
    Layout.bottomMargin: -Tokens.padding.small
    Layout.rightMargin: -Tokens.padding.small
    isRound: true
    type: IconButton.Text
    font: Tokens.font.icon.small
    padding: Tokens.padding.small
}
