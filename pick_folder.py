"""Run the native Windows folder dialog on its own GUI thread and process."""

import sys
import tkinter as tk
from tkinter import filedialog


def choose():
    root = tk.Tk()
    root.withdraw()
    try:
        root.attributes("-topmost", True)
        return filedialog.askdirectory(
            parent=root, title="Transcriber — Choose a folder", mustexist=True
        )
    finally:
        root.destroy()


if __name__ == "__main__":
    sys.stdout.buffer.write((choose() or "").encode("utf-8"))
