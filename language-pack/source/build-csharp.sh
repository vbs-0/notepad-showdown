#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
: "${ANDROID_HOME:?Set ANDROID_HOME to the Android SDK}"
: "${JAVA_HOME:?Set JAVA_HOME to the JDK}"
dotnet=${DOTNET_CLI:-dotnet}
args=(-p:AndroidSdkDirectory="$ANDROID_HOME" -p:JavaSdkDirectory="$JAVA_HOME")
if [[ -n ${SHOWDOWN_TRIMMER_ASSEMBLY:-} ]]; then
    args+=(-p:CustomAfterMicrosoftCommonTargets="$PWD/csharp/LocalTaskHost.targets"
           -p:ShowdownTrimmerAssembly="$SHOWDOWN_TRIMMER_ASSEMBLY")
fi
"$dotnet" build csharp/Notepad.csproj --configuration Release "${args[@]}" "$@"
mkdir -p build
apk=build/csharp-notepad.apk
cp csharp/bin/Release/net10.0-android/android-arm64/com.vbs.anotepad.csharp-Signed.apk "$apk"
"$ANDROID_HOME/build-tools/35.0.0/apksigner" verify "$apk"
echo "$PWD/$apk"
