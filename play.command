#!/bin/bash
# macOS: двойной щелчок запускает InfoQuiz. Ищет Python 3, в котором есть tkinter.
cd "$(dirname "$0")" || exit 1
shopt -s nullglob
for py in /Library/Frameworks/Python.framework/Versions/3.*/bin/python3 /usr/local/bin/python3 \
          "$HOME"/.local/share/uv/python/cpython-3.*/bin/python3 /opt/homebrew/bin/python3.1[0-9] \
          python3 /usr/bin/python3; do
    if command -v "$py" >/dev/null 2>&1 && "$py" -c "import tkinter" >/dev/null 2>&1; then
        "$py" -B play.pyw
        osascript -e 'tell application "Terminal" to close (every window whose name contains "play.command")' >/dev/null 2>&1 &
        exit 0
    fi
done
echo "tkinter bilan Python topilmadi. python.org saytidan Python 3.10+ ni o'rnating."
read -n 1 -s -r -p "Davom etish uchun istalgan tugmani bosing..."
