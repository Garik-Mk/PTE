# Procedural Texture Editor v0.5.1

## New in v0.5
- Layer system with active layer selection.
- Raster, solid color, and procedural noise layers.
- Layer opacity, visibility, locking, and blend modes.
- Duplicate, delete, reorder, merge-down, and rasterize.
- Project save/load in `.pte` format (ZIP + JSON + PNG layers).
- Existing Wahacraft mod-browser workflow remains available.

## Notes
- Noise layers keep their parameters in the project file and remain editable at the data level.
- The current UI does not yet include a full mask-painting workflow, although project format and document model already reserve space for masks.
- When drawing on a procedural or solid layer, it is rasterized automatically.

## Run
Use `run.bat`, or:

```powershell
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe main.py
```

## v0.5.1: Java-only resource discovery
Texture candidates come exclusively from Java registration and datagen code. The scanner resolves the Wahacraft cubeBlock helper and literal modLoc paths, skips registerSimpleBlockItem aliases, and checks the expected PNG paths in main and generated resources. Registration-only guesses are marked INFERRED. JSON models, blockstates, language files and unrelated PNGs are not indexed. Mod ID is obtained from Java, gradle.properties, or a conventional registry package as a fallback. This is a static pattern-based scanner, not a Java interpreter; arbitrary custom helpers and dynamic expressions may require further support.
