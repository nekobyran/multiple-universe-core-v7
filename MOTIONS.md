# Motion Credits and Licenses

The motion-packed GLB exports include four clips adapted from the Carnegie Mellon University (CMU) Graphics Lab Motion Capture Database via Bruce Hahne's MotionBuilder-friendly BVH conversion, mirrored at [una-dinosauria/cmu-mocap](https://github.com/una-dinosauria/cmu-mocap).

## Playback

Each of the nine characters has 27 clips in the downloadable GLB. The web player shows eight shortcuts. The motion library loads the other 19 clips on demand, without downloading the character again. The VRM files are avatars for motion supplied by a host application. The four new Blender projects also include the full set of 27 actions.

## Recalculate secondary motion in Blender

The downloadable clips already contain secondary movement. If you edit a pose or change a walk, you can use [the Blender 4.5 script](tools/cast_secondary_motion.py) to recalculate it. Select a character armature, choose its action, open the script in the Text Editor, and run it. The script activates a copy of the action. It does not save the file or replace the original action.

The script samples the studio rigs' local quaternion curves and hip translation. It uses the scene frame rate and the action’s cyclic setting. It simulates seven weighted helper bones at the waist, arms, thighs and calves, with spring damping and local contact limits. It does not simulate cloth or import constraints from a separate animation system. For the release clips, it uses four integration steps per 30 fps frame.

## Source clips

| Clip in GLB | CMU motion | CMU index description | GitHub source |
| --- | --- | --- | --- |
| `StudioWalk` | `07_01` | walk | [07_01.bvh](https://github.com/una-dinosauria/cmu-mocap/blob/master/data/007/07_01.bvh) |
| `Pirouette` | `05_02` | dance - expressive arms, pirouette | [05_02.bvh](https://github.com/una-dinosauria/cmu-mocap/blob/master/data/005/05_02.bvh) |
| `PortDeBras` | `05_12` | dance - arms held high, pointe tendue a terre, upper body rotation | [05_12.bvh](https://github.com/una-dinosauria/cmu-mocap/blob/master/data/005/05_12.bvh) |
| `Charleston` | `103_04` | charleston_side_by_side_female | [103_04.bvh](https://github.com/una-dinosauria/cmu-mocap/blob/master/data/103/103_04.bvh) |

Clip labels are local. Descriptions come from [cmu-mocap-index-text.txt](https://github.com/una-dinosauria/cmu-mocap/blob/master/cmu-mocap-index-text.txt).

## Conversion and retargeting

The conversion documented in Bruce Hahne's 2010 [READMEFIRST.txt](https://github.com/una-dinosauria/cmu-mocap/blob/master/READMEFIRST.txt) produced BVH files from CMU's ASF/AMC captures with `amc2bvh`, renamed joints for MotionBuilder, added a first-frame T-pose, and set `Frame Time` to `.0083333` (120 fps).

`mu_motion_pack.py` skips the T-pose when sampling, keeps every fourth frame, and extracts a shorter `StudioWalk` interval from `07_01`. It applies forward kinematics and yaw alignment, maps joints to the target skeleton, and exports continuous local quaternion deltas. Root motion is scaled for the character, grounded, stripped of net horizontal travel, and reduced in horizontal scale. Non-walk clips blend back to their opening pose. Tracks run at 30 fps and loop. The GLBs contain retargeted derivatives, and each imported clip records its source URL in `animations[].extras.source`.

## Attribution and license scope

The external motions remain under the CMU and Bruce Hahne terms in `READMEFIRST.txt`. CMU permits free research and commercial use worldwide, and Bruce Hahne adds no restrictions. These are source permissions, not an OSI or Creative Commons license. The GitHub mirror has no license label or `LICENSE` file.

> The data used in this project was obtained from mocap.cs.cmu.edu. The database was created with funding from NSF EIA-0196217.

The character models, rigs, textures, preview images, and self-made animations are credited to **Local Blender reconstruction** under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). GLB copyright and VRM license metadata carry the same license. Reuse requires attribution, a license link, a change notice, and must be noncommercial.

The four CMU-derived clips are not self-made and are not licensed under CC BY-NC 4.0 alone. `Walk` is a self-made action, separate from the CMU-derived `StudioWalk`. Retain both notices when redistributing files that contain both sets. Commercial use of the models or self-made actions requires separate permission. The CMU and Bruce Hahne terms expressly permit commercial use of the four source motions.
