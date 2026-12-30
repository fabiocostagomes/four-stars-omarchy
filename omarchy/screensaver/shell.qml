pragma ComponentBehavior: Bound

import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import "Scenes.js" as Scenes

// A short-lived display layer. Omarchy still owns the idle and lock deadlines.
ShellRoot {
    id: root
    readonly property int scene: Number(Quickshell.env("FOUR_STARS_SCENE"))
    readonly property string next: Quickshell.env("FOUR_STARS_NEXT") || ""
    property bool painted: false
    property bool eco: false
    property bool closing: false

    function dismiss() {
        if (closing) return
        closing = true
        if (!observer.running) {
            Qt.quit()
            return
        }
        // Quickshell kills children at shutdown. Close the pipe first so
        // the observer can finish one sample, with a hard exit deadline.
        exitDeadline.start()
        observer.stdinEnabled = false
    }

    Timer {
        id: exitDeadline
        interval: 80
        onTriggered: Qt.quit()
    }

    // A single observer exists only while this overlay is visible. Its stdin
    // closes on dismissal. Missing metrics must never block the lock screen.
    Process {
        id: observer
        command: ["/usr/bin/python3", "-I",
                  Quickshell.env("HOME") + "/.local/share/four-stars/omarchy/monitor.py",
                  String(Quickshell.processId), Quickshell.env("FOUR_STARS_NAME")]
        stdinEnabled: true
        onExited: if (root.closing) Qt.quit()
        stdout: SplitParser {
            onRead: data => { root.eco = data.trim() === "eco" }
        }
    }
    property double startTime: 0

    // Commit one step per launch, including on multi-monitor setups. Previews
    // and pinned scenes pass no next value. A failed first frame consumes none.
    FileView {
        id: cursorFile
        path: Quickshell.env("HOME") + "/.local/state/four-stars/screensaver.next"
        atomicWrites: true
        blockWrites: true
        printErrors: false
    }

    function firstFrame() {
        if (painted) return
        painted = true
        startTime = Date.now()
        observer.running = true
        if (next) cursorFile.setText(next + "\n")
    }

    Timer {
        interval: 7000
        running: !root.painted
        onTriggered: root.dismiss()
    }

    // Catch media keys and activity on a different seat/output, including
    // input intercepted by the compositor before it reaches a surface.
    IdleMonitor {
        timeout: 1
        respectInhibitors: false
        property bool armed: false
        onIsIdleChanged: {
            if (isIdle) armed = true
            else if (armed) root.dismiss()
        }
    }

    // A session lock has its own Wayland surface. Stop drawing behind it,
    // including on a manual lock or when the Omarchy shell disappears.
    Process {
        id: lockCheck
        command: ["timeout", "2s", "omarchy-shell", "lock", "isLocked"]
        stdout: StdioCollector {
            onStreamFinished: if (text.trim() !== "false") root.dismiss()
        }
        onExited: code => { if (code !== 0) root.dismiss() }
    }

    Timer {
        interval: 2500
        running: true
        repeat: true
        onTriggered: if (!lockCheck.running) lockCheck.running = true
    }

    Variants {
        model: Quickshell.screens
        // Quickshell supplies a Wayland implementation of PanelWindow at
        // runtime. Its .qmltypes file only describes the abstract interface.
        PanelWindow { // qmllint disable uncreatable-type
            id: output
            required property var modelData
            screen: modelData
            anchors { top: true; bottom: true; left: true; right: true }
            WlrLayershell.layer: WlrLayer.Overlay
            WlrLayershell.namespace: "org.omarchy.screensaver"
            WlrLayershell.keyboardFocus: WlrKeyboardFocus.Exclusive
            exclusionMode: ExclusionMode.Ignore
            color: "#030611"

            Canvas {
                id: art
                // The texture follows the display ratio, capped even on a
                // Retina screen. Only the chosen scene allocates layers.
                readonly property real ratio: Math.max(1.6, Math.min(16/9, output.width / Math.max(1, output.height)))
                // Wayland can expose a 2× screen with a 1.5× surface.
                // The canvas backing store follows the window's ratio.
                readonly property real dpr: Window.window ? Math.max(1, Window.window.devicePixelRatio) : 1
                height: Math.round(Math.max(660, Math.min(900, output.height * dpr)) / dpr)
                width: Math.round(height * ratio)
                anchors.centerIn: parent
                scale: Math.max(output.width / width, output.height / height)
                smooth: true
                antialiasing: true
                focus: true
                Component.onCompleted: forceActiveFocus()
                Keys.onPressed: event => { event.accepted = true; root.dismiss() }
                property var draw: null
                onCanvasSizeChanged: draw = null
                onDprChanged: draw = null
                onPaint: {
                    try {
                        if (!draw) draw = Scenes.create(getContext("2d"), root.scene, width, height, dpr)
                        draw(root.painted ? (Date.now() - root.startTime) / 1000 : 0)
                    } catch (error) {
                        console.error("Four Stars", error)
                        root.dismiss()
                    }
                }
                onPainted: if (draw) root.firstFrame()

                Timer {
                    // The moonlit sea and drifting sphere move more slowly.
                    interval: (root.scene === 0 || root.scene === 2 ? 84 : 66) * (root.eco ? 2 : 1)
                    repeat: true
                    running: art.available && art.visible && !root.closing
                    onTriggered: art.requestPaint()
                }
            }

            MouseArea {
                anchors.fill: parent
                hoverEnabled: true
                acceptedButtons: Qt.AllButtons
                cursorShape: Qt.BlankCursor
                property real originX: 0
                property real originY: 0
                onEntered: { originX = mouseX; originY = mouseY }
                onPositionChanged: {
                    if (Math.abs(mouseX - originX) + Math.abs(mouseY - originY) > 4) root.dismiss()
                }
                onPressed: root.dismiss()
                onWheel: root.dismiss()
            }
        }
    }
}
