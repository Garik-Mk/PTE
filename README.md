# Procedural Texture Editor (PTE)

![Version](https://img.shields.io/badge/version-0.7.3-blue)
![Python](https://img.shields.io/badge/Python-3-blue)
![PySide6](https://img.shields.io/badge/GUI-PySide6-green)
![Status](https://img.shields.io/badge/status-in%20development-orange)

**A procedural texture editor designed for Minecraft modders, pixel artists, and game developers.**

PTE combines pixel art editing, procedural texture generation, non-destructive layers, and an interactive 3D workspace into a single desktop application.

Originally developed for [Wahacraft](https://github.com/Garik-Mk/wahacraft), the editor aims to simplify the creation of visually consistent textures, complex materials, and multiblock structures.

## Features

### Pixel Art Editing

- Pixel-accurate drawing with configurable brush size.
- Pencil, eraser, flood fill, eyedropper, line, rectangle, and ellipse tools.
- Seamless wraparound painting.
- RGBA color and transparency support.
- Custom color palettes.
- Adjustable zoom and pixel grid.
- Undo and redo.
- PNG import and export.
- Default 16×16 resolution with customizable texture dimensions.

### Procedural Texture Generation

Generate deterministic, seamless textures using configurable procedural algorithms.

| Generator | Applications |
|---|---|
| White Noise | Random pixel variation |
| Value Noise | Smooth surface variation |
| Perlin Noise | Natural organic patterns |
| FBM | Fractal terrain and rock textures |
| Worley | Cellular structures |
| Voronoi | Crystalline and segmented materials |
| Ridge | Sharp geological formations |
| Cracks | Fractured surfaces |
| Grains | Sand, dust, and granular materials |
| Minerals | Mineral deposits and inclusions |

Generator parameters include seed, scale, octaves, persistence, contrast, color quantization, and RGBA color endpoints.

Procedural layers can be modified after creation, with live previews in both 2D and 3D.

### Layer-Based Editing

- Raster layers.
- Solid color layers.
- Editable procedural layers.
- Layer masks.
- Opacity and visibility controls.
- Layer locking.
- Layer duplication and reordering.
- Layer merging and rasterization.

Supported blend modes:

| Normal | Multiply | Screen |
|---|---|---|
| Overlay | Add | Subtract |

### Interactive 3D Workspace

Create and preview entire multiblock structures directly inside the editor.

- Add blocks in all six spatial directions.
- Build structures on a three-dimensional coordinate grid.
- Assign independent textures to each block face.
- Share textures between multiple faces and blocks.
- Select faces directly in the 3D viewport.
- Edit textures using the synchronized 2D canvas.
- Preview texture changes in real time.
- Rotate and zoom the camera.
- Sample colors directly from visible block surfaces.
- Switch between 2D, 3D, and split workspace modes.

### Seamless and Rotation-Compatible Textures

PTE supports seamless texture creation across both axes, including optional compatibility with quarter-turn rotations.

- Live tiled texture previews.
- Randomized 90°, 180°, and 270° rotation previews.
- Linked boundary pixels.
- Automatic edge matching for square textures.
- Non-destructive composite edge correction.

Rotation-compatible edge matching preserves the texture interior while equalizing its outermost pixel ring.

### Minecraft Integration

PTE provides tools specifically designed for Minecraft mod development.

- Java source-code-based resource discovery.
- NeoForge registration and datagen analysis.
- Import registered full-cube block models from authored or generated Minecraft JSON, with inherited texture mappings.
- Detection of existing and missing textures.
- Direct texture export to mod resource directories.
- Vanilla texture browsing.
- Loading textures from local Minecraft client JAR files.
- Color sampling from existing Minecraft textures.
- External PNG texture import.

Vanilla Minecraft assets are loaded locally and are neither bundled with the editor nor modified.

#### Editing a complete block

1. Open your mod project in the Texture Library. If its JSON files are generated, run the mod's `runData` task first.
2. Choose **Block models** in the library filter. Double-click a block or use **Open in new scene**.
3. Click a face in 3D (or select it with the Face dropdown) to edit its texture in 2D.
4. Save each edited texture with **Save texture** / Ctrl+S. Save a `.ptscene` to preserve the editable multi-face workspace.
5. To add another modeled block without replacing the workspace, use **Use in scene → Add adjacent block** or **+ Block → From mod block…**.

Faces and blocks that reference the same PNG share one editable document. Distinct PNG references remain independent. Missing textures can be drawn and saved to their discovered mod paths. Original texture-only library modes remain available.

## Installation

### Requirements

- Python 3.11 or 3.12 recommended
- PySide6
- NumPy
- Pillow
- Git

A Minecraft installation is optional and is only required for browsing vanilla textures.

### Windows

Clone the repository:

    git clone https://github.com/Garik-Mk/PTE.git
    cd PTE\src

Create a virtual environment:

    py -3 -m venv .venv

Install dependencies:

    .venv\Scripts\python.exe -m pip install -r requirements.txt

Launch the application:

    .venv\Scripts\python.exe main.py

### Linux / macOS

    git clone https://github.com/Garik-Mk/PTE.git
    cd PTE/src

    python3 -m venv .venv
    .venv/bin/python -m pip install -r requirements.txt
    .venv/bin/python main.py

Cross-platform GUI compatibility is still being evaluated.

## Workspace

The interface is divided into three primary areas.

| Area | Purpose |
|---|---|
| Texture Library | Browse mod resources and select textures |
| Central Workspace | Interactive 3D scene and 2D texture editor |
| Properties Panel | Layers, colors, masks, and tiled previews |

Users can resize workspace areas and switch between different editing modes.

## Keyboard Shortcuts

| Shortcut | Action |
|---|---|
| B | Pencil |
| E | Eraser |
| G | Flood fill |
| I | Eyedropper |
| L | Line |
| R | Rectangle |
| O | Ellipse |
| Ctrl + Z | Undo |
| Ctrl + Y | Redo |
| Ctrl + S | Save texture to mod |
| Ctrl + 1 | Split workspace |
| Ctrl + 2 | 2D workspace |
| Ctrl + 3 | 3D workspace |

### 3D Navigation

| Input | Action |
|---|---|
| Left click | Select block face |
| Shift + left click | Sample color |
| Right mouse drag | Orbit camera |
| Mouse wheel | Zoom |
| Right click | Context menu |

## Project File Formats

| Extension | Description |
|---|---|
| `.png` | Final exported RGBA texture |
| `.pte` | Editable texture project |
| `.ptscene` | Complete editable 3D scene |

PTE projects preserve layers, procedural parameters, masks, and texture settings.

PTSCENE projects additionally preserve block positions, face assignments, shared textures, and editable texture documents.

## Project Structure

    PTE/
    ├── README.md
    ├── .gitignore
    └── src/
        ├── main.py
        ├── requirements.txt
        ├── pte/
        │   ├── document.py
        │   ├── minecraft.py
        │   ├── mod_browser.py
        │   ├── noise.py
        │   ├── noise_dialog.py
        │   ├── reference.py
        │   ├── rotation.py
        │   ├── scene.py
        │   ├── scene_ui.py
        │   ├── ui.py
        │   └── widgets.py
        └── tests/

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Application logic |
| PySide6 / Qt | Desktop graphical interface |
| NumPy | Numerical and procedural computation |
| Pillow | Image processing |
| JSON | Project metadata |
| ZIP | Project serialization |
| Software renderer | Interactive 3D visualization |

## Development Roadmap

- [x] Pixel art editor
- [x] Seamless painting
- [x] Procedural noise generation
- [x] Custom color palettes
- [x] Minecraft resource integration
- [x] Non-destructive layers
- [x] Layer masks
- [x] Editable procedural layers
- [x] Interactive 3D workspace
- [x] Multiblock structures
- [x] Independent block face textures
- [x] Rotation-compatible seamless textures
- [ ] Material preset library
- [x] Full-cube Minecraft JSON model importing
- [ ] Non-cubic block geometry
- [ ] UV mapping and editing
- [ ] Direct 3D texture painting
- [ ] Scene-wide undo and redo
- [ ] Advanced lighting and rendering
- [ ] Batch texture generation
- [ ] PBR material generation
- [ ] Standalone executable distribution

## Testing

Run the automated test suite from the `src` directory:

    python -m unittest discover -s tests -v

The test suite covers texture editing, procedural generation, layer compositing, Minecraft resource discovery, project serialization, rotation compatibility, and 3D scene operations.

GUI smoke tests require PySide6.

## Current Limitations

PTE is currently under active development.

The 3D renderer supports standard cubic geometry. The model importer follows local JSON parents and texture aliases, with built-in support for the common vanilla cube, cube_all, cube_column, cube_bottom_top, cube_top, orientable and orientable_with_bottom templates. It also supports a single explicit full cube with six standard UV faces. It shows one unrotated blockstate variant (preferring north/default); multipart, rotated-only models, custom geometry/UVs and references to textures outside the mod namespace are not imported. Unsupported models are reported in Scan details. Direct surface painting, game-accurate lighting, and advanced transparency sorting are not yet implemented.

Minecraft resource discovery is primarily designed around NeoForge-style Java registrations and datagen conventions.

## Related Projects

**[Wahacraft](https://github.com/Garik-Mk/wahacraft)** — a Warhammer 40,000-inspired Minecraft modification and the original motivation behind PTE.

## Feedback

Bug reports, feature requests, and suggestions are welcome through [GitHub Issues](https://github.com/Garik-Mk/PTE/issues).

When reporting a bug, please include the application version, operating system, reproduction steps, and relevant error messages.

---

**Procedural Texture Editor — Create textures. Build materials. Design worlds.**

PTE is an independent project and is not affiliated with Mojang or Microsoft.