#!/usr/bin/env python3
"""
main.py — Entry point for the BusLine Sort Visualizer GUI.

Run:
    python3 Sort/gui/main.py
"""

import sys
import os

# Ensure Sort/gui directory is on sys.path
_GUI_DIR = os.path.dirname(os.path.abspath(__file__))
if _GUI_DIR not in sys.path:
    sys.path.insert(0, _GUI_DIR)

import tkinter as tk
from app import App

def main():
    root = tk.Tk()
    app = App(root)
    root.mainloop()

if __name__ == "__main__":
    main()
