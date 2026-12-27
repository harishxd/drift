pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Shapes
import M3Shapes
import Caelestia.Config
import qs.components
import qs.services

// One rounded piece per app with the app's icon sitting on it. The fourth piece is everything else.
Item {
    id: root

    required property var parts // Always 4: { name, seconds, colour }
    property string lit // The app to point out. One without its own piece belongs to the last piece
    property string pointed // The piece under the pointer
    property real strokeWidth: 18
    property real pinSize: 46
    property bool open

    readonly property int litPiece: {
        const i = parts.findIndex(p => p.name === lit);
        return !lit ? -1 : i < 0 ? 3 : i;
    }
    signal tapped(name: string)

    readonly property real arcRadius: (Math.min(width, height) - pinSize) / 2
    readonly property var arcs: {
        const used = parts.filter(p => p.seconds >= 30);
        const sum = used.reduce((s, p) => s + p.seconds, 0);
        // The round ends reach half a stroke past each end of a piece
        const gap = used.length > 1 ? (strokeWidth + 5) / arcRadius * 180 / Math.PI : 0;
        let at = gap / 2;
        return parts.map(p => {
            const on = open && p.seconds >= 30;
            const sweep = on ? Math.min(359.9, Math.max(0.2, p.seconds / sum * (360 - gap * used.length))) : 0;
            const arc = {
                on,
                sweep,
                start: open ? at : 0
            };
            if (on)
                at += sweep + gap;
            return arc;
        });
    }

    Component.onCompleted: open = true

    StyledRect {
        anchors.centerIn: parent
        implicitWidth: root.arcRadius * 2 + root.strokeWidth
        implicitHeight: implicitWidth
        radius: Tokens.rounding.full
        color: "transparent"
        border.width: root.strokeWidth
        border.color: Colours.palette.m3secondaryContainer
        opacity: root.arcs.some(a => a.on) ? 0 : 0.5

        Behavior on opacity {
            Anim {
                type: Anim.DefaultEffects
            }
        }
    }

    Repeater {
        model: 4

        Item {
            id: piece

            required property int index
            readonly property var arc: root.arcs[index]
            readonly property var part: root.parts[index]
            readonly property bool lit: root.litPiece === index
            readonly property bool faded: root.litPiece >= 0 && !lit
            readonly property real middle: (start + sweep / 2) * Math.PI / 180
            readonly property bool pinned: index < 3 && arc.on && arc.sweep * Math.PI / 180 * root.arcRadius > root.pinSize * 0.8
            property real start: arc.start
            property real sweep: arc.sweep
            property real thickness: root.strokeWidth + (lit ? 5 : 0)

            anchors.fill: parent
            z: -index
            opacity: !arc.on ? 0 : faded ? 0.3 : 1
            layer.enabled: opacity < 1 // Fades the arc and its icon as one picture

            Shape {
                anchors.fill: parent
                preferredRendererType: Shape.CurveRenderer

                ShapePath {
                    fillColor: "transparent"
                    strokeColor: piece.part.colour
                    strokeWidth: piece.thickness
                    capStyle: ShapePath.RoundCap

                    PathAngleArc {
                        centerX: root.width / 2
                        centerY: root.height / 2
                        radiusX: root.arcRadius
                        radiusY: root.arcRadius
                        startAngle: piece.start - 90
                        sweepAngle: Math.max(0.1, piece.sweep)
                    }

                    Behavior on strokeColor {
                        CAnim {}
                    }
                }
            }

            MaterialShape {
                x: root.width / 2 + root.arcRadius * Math.sin(piece.middle) - width / 2
                y: root.height / 2 - root.arcRadius * Math.cos(piece.middle) - height / 2
                implicitSize: root.pinSize
                shape: MaterialShape.Cookie9Sided
                color: piece.part.colour
                scale: !piece.pinned ? 0 : piece.lit ? 1.12 : 1

                AppIcon {
                    anchors.centerIn: parent
                    name: piece.part.name
                    size: root.pinSize * 0.6
                }

                Behavior on color {
                    CAnim {}
                }

                Behavior on scale {
                    Anim {
                        type: Anim.FastSpatial
                    }
                }
            }

            Behavior on start {
                Anim {
                    type: Anim.StandardSmall
                    duration: Tokens.anim.durations.expressiveFastSpatial
                }
            }

            Behavior on sweep {
                Anim {
                    type: Anim.StandardSmall
                    duration: Tokens.anim.durations.expressiveFastSpatial
                }
            }

            Behavior on thickness {
                Anim {
                    type: Anim.FastSpatial
                }
            }

            Behavior on opacity {
                Anim {
                    type: Anim.DefaultEffects
                }
            }
        }
    }

    TapHandler {
        onTapped: root.tapped(root.pointed)
    }

    HoverHandler {
        id: hover

        function find(): string {
            const x = point.position.x - root.width / 2;
            const y = point.position.y - root.height / 2;
            if (!hovered || Math.abs(Math.hypot(x, y) - root.arcRadius) > root.pinSize / 2)
                return "";
            const angle = (Math.atan2(x, -y) * 180 / Math.PI + 360) % 360;
            const i = root.arcs.findIndex(a => a.on && angle >= a.start - 4 && angle <= a.start + a.sweep + 4);
            return i < 0 ? "" : root.parts[i].name;
        }

        cursorShape: root.pointed && root.pointed !== root.parts[3].name ? Qt.PointingHandCursor : Qt.ArrowCursor

        onPointChanged: root.pointed = find()
        onHoveredChanged: root.pointed = find()
    }
}
