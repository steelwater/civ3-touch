#!/usr/bin/env bash
set -euo pipefail
output=$(mktemp -d)
trap 'rm -rf "$output"' EXIT
"${JAVA_HOME:+$JAVA_HOME/bin/}javac" -d "$output" \
  android/app/src/main/java/org/civ3touch/spike/SaveFiles.java \
  android/app/src/main/java/org/civ3touch/spike/AutosaveRotation.java \
  tests/saves/SaveFilesTest.java tests/saves/AutosaveRotationTest.java
"${JAVA_HOME:+$JAVA_HOME/bin/}java" -cp "$output" org.civ3touch.spike.SaveFilesTest
"${JAVA_HOME:+$JAVA_HOME/bin/}java" -cp "$output" org.civ3touch.spike.AutosaveRotationTest
