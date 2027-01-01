# Character Studio 13.3 motion tools

## Playing a model

Open the regular Blender project to edit an action. Open the high-poly project for surface work. Both contain the same 27 motion actions and ten face poses and need no external process for playback. In Blender 4.5, view layer `01 游戏装束` shows the outfit. Switch to `05 形体与关节` to see the fitting mesh.

The GLB includes joint tracks for the body, hair and clothing. Hardware such as a buckle or reactor stays attached to its mount. Flexible sections have their own controls, including folded cuffs, suspended ties and skirt panels.

Firefly starts with her four light membranes tucked into the back core. Select **Takeoff**, **Hover**, **Fly** and **Land** in sequence. In Blender, the animated property `展翼` on the armature runs from 0 to 1. To pose the membranes by hand, unlink the action first or edit its curve.

## Recalculate an edited action

1. Extract the [motion tools](https://github.com/nekobyran/multiple-universe-core-v7/releases/download/v13.3/mu13-physics.zip) together. On Windows x64, keep `wardrobe.exe` beside `cast_wardrobe.py`. Other platforms can compile [the Rust source](tools/wardrobe.rs) with a Rust 2021 toolchain and place the executable named `wardrobe` beside the script.
2. In the single-character file, select the armature and choose the edited action. Leave its frame range and cyclic playback setting consistent with the movement.
3. In Blender’s Text Editor open [cast_wardrobe.py](tools/cast_wardrobe.py) from disk and run it. The script reads the active action and the armature’s `Wardrobe` data. It starts a local solver, creates an action copy and sets it active. It does not save the project. Inspect that copy before saving.
4. To update the seven soft-body helpers as well, run [cast_secondary_motion.py](tools/cast_secondary_motion.py) on the selected action. Each tool makes its own copy. See [motion credits](MOTIONS.md) for source data and terms.

## Collision model

The solver follows the moving anchors of each piece. It integrates inertia, gravity and material-specific damping, then corrects length, seam and contact constraints. It projects a moving strand away from the garment and applies a mass-weighted correction to the garment. For Web, this includes her fringe, hood, upper mantle and articulated cape. A support surface follows the movement of her hips, knees and boots under the eight long panels. The contact measurements refer to the sampled control points. They do not certify that every triangle stays clear in every custom pose.

VRM 0.x files expose spring groups and collider spheres to the host. The host supplies motion and updates the springs. Hair can react to colliders on moving cloth. The reverse direction uses head-relative approximations for the hair to avoid cyclic spring dependencies. The VRM does not run the Rust solver or carry the 27 clips. Firefly’s four `Wing.*` joints start at scale 0.002 inside the core. A host can scale each to 1 to show the wings.

The implementation uses original code. Reference implementations consulted for the constraints and host behavior include [PositionBasedDynamics](https://github.com/InteractiveComputerGraphics/PositionBasedDynamics), [three-vrm spring bones](https://github.com/pixiv/three-vrm/tree/dev/packages/three-vrm-springbone) and [UniVRM](https://github.com/vrm-c/UniVRM). The solver uses the Rust standard library. The Blender scripts use Blender’s bundled Python and NumPy.
