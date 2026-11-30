#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
classes=$(mktemp -d)
trap 'rm -rf -- "$classes"' EXIT
"${JAVA_HOME:+$JAVA_HOME/bin/}javac" -d "$classes" \
    common/src/java/com/vbs/anotepad/Note.java java/NativeNotes.java \
    tests/java/android/system/*.java tests/java/com/vbs/anotepad/ModelCheck.java
"${JAVA_HOME:+$JAVA_HOME/bin/}java" -cp "$classes" com.vbs.anotepad.ModelCheck
