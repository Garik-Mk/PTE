# Procedural Texture Editor v0.7.3 — Cube model import

Install dependencies with `python -m pip install -r requirements.txt` and start with `python main.py` from this directory. This release adds full-cube model import; existing PTE and PTSCENE formats, Java scanner, procedural layers, masks, and PNG export remain compatible.

## Workspace
- Left: texture library. Open a mod, search, filter existing/missing resources. Double-click or Open in new scene replaces the current workspace after confirmation. Use in scene adds a neighbor or assigns a face without resetting the scene. Right-click a resource for the same commands. Refresh and scan diagnostics are in the `⋯` menu.
- Central: split 3D scene and 2D face editor; resize via splitter. Switch between Split (Ctrl+1), 2D (Ctrl+2), and 3D (Ctrl+3). The side docks can be hidden/restored via View.
- 3D: click a face, use `+ Block` to place a neighbor; `Texture` changes the selected face. `Scene` contains removal, camera reset and Minecraft JAR selection. Right-click without dragging opens a contextual menu; right-drag orbits; wheel zooms; Shift+click samples color. Added blocks become selected. Reference textures remain read-only until copied independently.
- 2D: icon rail with Pencil (B), Eraser (E), Fill (G), Eyedropper (I), Line (L), Rectangle (R), Ellipse (O). Hover to read tool names; color, alpha and brush size are above the canvas, zoom/grid/seamless controls below.
- Right: Layers, Colors, Tile tabs. Use `+ Layer` to create raster, solid, or noise layers. Layer actions and right-click menu contain duplication, movement, merge, rasterization and deletion. Mask actions are grouped; edit-noise and paint-mask controls appear when relevant.
- Top: save active texture to mod (Ctrl+S), or use Save… for .ptscene, .pte, or PNG. File menu also contains these operations.

## Limits
Ordinary cube geometry only; JSON import supports standard full cubes and one unrotated variant. No multipart models, custom UVs, rotated-only variants, direct 3D painting, scene-wide undo, game lighting or transparency sorting. In 3D reference selection, the 2D editor stays on the last editable texture. Save the full scene before opening another workspace. Vanilla assets are read from a local Minecraft JAR, never bundled or modified.

## Verification
49 core tests pass, including cube-model imports and texture links. Python syntax checked. Three optional GUI smoke tests require PySide6; skipped in the build environment because PySide6 is unavailable. To run all tests on your PC after installing dependencies:

```powershell
python -m unittest discover -s tests -v
```

## v0.7.2 — quarter-turn seams
In the **Tile** tab, enable **Random 90° rotations** to preview a stable mixed orientation grid. Enable **Match edges for 90° rotations** to link corresponding edge pixels during painting (also masks) and non-destructively equalize the outermost RGBA pixel ring of the composite, including procedural layers. All four edge profiles and their reversals match. The interior is untouched; the transition from the edge ring to the interior may still require manual artistic adjustment. Works on square textures only. The setting is undoable and saved per texture in `.pte` and `.ptscene`; PNG exports include the adjusted composite. It does not change mod Java or blockstate files, and rotations in the Tile tab are a preview rather than 3D model rotation.

## v0.7.3 — cube model import
Open the mod folder and switch the Texture Library to **Block models**. Open a block in a new scene, or add it next to the selected face via **Use in scene → Add adjacent block**. Model inheritance and texture aliases assign the six faces automatically. The active face controls the document and PNG save target, and faces with the same texture reference are linked. Generated model/blockstate JSON is read from `src/generated/resources` as well as `src/main/resources`; run the mod's `runData` if needed. Unsupported models and invalid references appear in Scan details. Existing individual texture modes and project formats are unchanged.
