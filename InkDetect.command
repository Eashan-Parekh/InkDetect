#!/bin/bash
# Double-click to start InkDetect. Close this window, or press Control-C, to stop it.
cd "$(dirname "$0")" || exit 1
./start.sh
status=$?
if [ $status -ne 0 ] && [ $status -ne 130 ]; then
  echo
  read -r -p "InkDetect stopped. Press Return to close this window."
fi
