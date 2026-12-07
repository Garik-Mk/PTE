# Procedural Texture Editor v0.2
Python 3.10+ recommended. On Windows run `run.bat`, or:

```
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe main.py
```

Pencil / Eraser, brush size, color selection, integer zoom, pixel grid, wrap on both axes, live tile preview (2/3/5/9), PNG import/export, undo/redo. File > New sets arbitrary dimensions up to 1024. Draw from inside the canvas across an edge to wrap; the preview is read-only. Export directly to a chosen Minecraft resource directory using the save dialog. Project persistence and procedural generators are not yet implemented. Layer data model exists; layer UI is planned. Tests: `python -m unittest discover -s tests`.

## v0.2
Brush footprint overlay (including wrapped pixels), Fill, Eyedropper, Line, Rectangle, Ellipse, Mars/Stone/Classic palettes and session-only custom palette. Shapes preview while dragging and commit as one undo operation.
