import QtQuick 2.7
import QtQuick.Controls 2.0
import QtQuick.Layouts 1.3
import QtQuick.Controls.Material 2.2
import Vedder.vesc.utility 1.0
import Vedder.vesc.commands 1.0

Item {
id: mainItem
anchors.fill: parent
anchors.margins: 5

property Commands mCommands: VescIf.commands()

property bool isBraking: false
property real targetCurrent: 0.0
property real currentNow: 0.0
property real rampDuration: 2.0
property real rampStartCurrent: 0.0
property real rampEndCurrent: 0.0
property int rampSteps: 1
property int rampStepCount: 0

function startRamp(endCurrent, durationSec) {
rampTimer.stop()

rampStartCurrent = currentNow
rampEndCurrent = endCurrent
rampDuration = Math.max(0.1, durationSec)

rampSteps = Math.max(1, Math.round((rampDuration * 1000) / rampTimer.interval))
rampStepCount = 0

targetCurrent = rampEndCurrent
rampTimer.start()
}

function brakeOn() {
isBraking = true
startRamp(currentBox.realValue, rampTimeBox.realValue)
statusText.text = "Ramping brake on"
}

function brakeOff() {
startRamp(0.0, rampDownTimeBox.realValue)
statusText.text = "Ramping brake off"
}

function stopAll() {
rampTimer.stop()
testTimer.stop()
currentNow = 0.0
targetCurrent = 0.0
isBraking = false
mCommands.setCurrent(0)
mCommands.setCurrent(0)
statusText.text = "Stopped"
}

ColumnLayout {
anchors.fill: parent
spacing: 10

GroupBox {
title: qsTr("Brake Motor (Local VESC Only)")
Layout.fillWidth: true

ColumnLayout {
anchors.fill: parent

DoubleSpinBox {
id: currentBox
Layout.fillWidth: true
decimals: 1
prefix: "Target Brake Current: "
suffix: " A"
realFrom: 0.0
realTo: 80.0
realValue: 10.0
realStepSize: 1.0
}

DoubleSpinBox {
id: rampTimeBox
Layout.fillWidth: true
decimals: 1
prefix: "Ramp Up Time: "
suffix: " s"
realFrom: 0.1
realTo: 30.0
realValue: 2.0
realStepSize: 0.1
}

DoubleSpinBox {
id: rampDownTimeBox
Layout.fillWidth: true
decimals: 1
prefix: "Ramp Down Time: "
suffix: " s"
realFrom: 0.1
realTo: 30.0
realValue: 1.0
realStepSize: 0.1
}

RowLayout {
Layout.fillWidth: true

Button {
Layout.fillWidth: true
text: "Brake ON"

onClicked: {
brakeOn()
}
}

Button {
Layout.fillWidth: true
text: "Brake OFF"

onClicked: {
brakeOff()
}
}
}

Button {
Layout.fillWidth: true
text: "Stop All"

onClicked: {
stopAll()
}
}
}
}

GroupBox {
title: qsTr("Simple Brake Test")
Layout.fillWidth: true

ColumnLayout {
anchors.fill: parent

DoubleSpinBox {
id: delayBox
Layout.fillWidth: true
decimals: 1
prefix: "Delay Before Brake: "
suffix: " s"
realFrom: 0.0
realTo: 30.0
realValue: 2.0
realStepSize: 0.5
}

DoubleSpinBox {
id: holdBox
Layout.fillWidth: true
decimals: 1
prefix: "Hold Time at Target: "
suffix: " s"
realFrom: 0.1
realTo: 60.0
realValue: 3.0
realStepSize: 0.5
}

RowLayout {
Layout.fillWidth: true

Button {
Layout.fillWidth: true
text: "Run Test"

onClicked: {
testTimer.state = 0
testTimer.start()
}
}

Button {
Layout.fillWidth: true
text: "Abort Test"

onClicked: {
stopAll()
statusText.text = "Test aborted"
}
}
}
}
}

GroupBox {
title: qsTr("Live Values")
Layout.fillWidth: true
Layout.fillHeight: true

ColumnLayout {
anchors.fill: parent

Text {
id: statusText
Layout.fillWidth: true
color: "white"
text: "Idle"
}

Text {
id: valText
Layout.fillWidth: true
Layout.fillHeight: true
color: "white"
font.family: "DejaVu Sans Mono"
text: "No data yet"
}
}
}
}

Timer {
id: rampTimer
interval: 100
repeat: true
running: false

onTriggered: {
rampStepCount += 1

var alpha = rampStepCount / rampSteps
if (alpha > 1.0) {
alpha = 1.0
}

currentNow = rampStartCurrent + (rampEndCurrent - rampStartCurrent) * alpha
mCommands.setCurrent(currentNow)

if (alpha >= 1.0) {
rampTimer.stop()
currentNow = rampEndCurrent
mCommands.setCurrent(currentNow)

if (currentNow <= 0.001) {
currentNow = 0.0
isBraking = false
statusText.text = "Brake off"
} else {
isBraking = true
statusText.text = "Holding brake current"
}
}
}
}

Timer {
id: testTimer
property int state: 0
interval: 100
repeat: false
running: false

onTriggered: {
if (state === 0) {
statusText.text = "Waiting before brake..."
interval = delayBox.realValue * 1000
state = 1
start()
} else if (state === 1) {
brakeOn()
interval = rampTimeBox.realValue * 1000 + holdBox.realValue * 1000
state = 2
start()
} else if (state === 2) {
brakeOff()
interval = rampDownTimeBox.realValue * 1000
state = 3
start()
} else {
statusText.text = "Test complete"
state = 0
interval = 100
}
}
}

Timer {
id: aliveTimer
interval: 100
running: true
repeat: true

onTriggered: {
if (VescIf.isPortConnected()) {
if (isBraking || rampTimer.running) {
mCommands.sendAlive()
}
mCommands.getValues()
}
}
}

Connections {
target: mCommands

function onValuesReceived(values, mask) {
valText.text = ""
valText.text += "Input Voltage : " + Number(values.v_in).toFixed(2) + " V\n"
valText.text += "Motor Current : " + Number(values.current_motor).toFixed(2) + " A\n"
valText.text += "Input Current : " + Number(values.current_in).toFixed(2) + " A\n"
valText.text += "ERPM : " + Number(values.rpm).toFixed(2) + "\n"
valText.text += "Duty : " + Number(values.duty_now * 100.0).toFixed(2) + " %\n"
valText.text += "MOS Temp : " + Number(values.temp_mos).toFixed(2) + " C\n"
valText.text += "Motor Temp : " + Number(values.temp_motor).toFixed(2) + " C\n"
valText.text += "Brake Cmd : " + Number(currentNow).toFixed(2) + " A\n"
valText.text += "Target Cmd : " + Number(targetCurrent).toFixed(2) + " A\n"
valText.text += "Brake State : " + (isBraking ? "ON" : "OFF") + "\n"
}
}
}