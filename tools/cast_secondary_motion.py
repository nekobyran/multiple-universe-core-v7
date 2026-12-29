"""Recalculate the seven secondary-motion channels in a copy of a studio action.

In Blender 4.5 select the character armature and its action, then run this text.
The new action is active but this script never writes a .blend file to disk.
"""
from math import tau
from mathutils import Vector, Matrix, Quaternion
import bpy
import numpy as np

# Natural frequency in Hz, damping ratio and maximum excursion in metres.
# The coefficients and contact projection are those used for the published clips.
MATERIALS = {
    "Waist": (3.7, 0.68, 0.005),
    "Arm": (4.8, 0.64, 0.006),
    "Thigh": (4.1, 0.58, 0.009),
    "Calf": (5.5, 0.67, 0.005),
}


def sample_motion(rig, action, times):
    """Evaluate the original local rig channels, excluding old tissue offsets."""
    bones = rig.data.bones
    points = [b for b in bones if b.name.startswith("Soft.") and b.name.split(".")[1] in MATERIALS]
    if not points:
        raise ValueError("Select one of the rigged Character Studio models.")
    curves = {(f.data_path, f.array_index): f for f in action.fcurves}
    tracks = {}

    def samples(channel, defaults):
        columns = []
        for i, default in enumerate(defaults):
            curve = curves.get((channel, i))
            values = [curve.evaluate(t) for t in times] if curve else [default] * len(times)
            columns.append(values)
        return np.array(columns, dtype=float).T

    for tip in points:
        for bone in tip.parent_recursive:
            if bone.name not in tracks:
                path = rig.pose.bones[bone.name].path_from_id("rotation_quaternion")
                tracks[bone.name] = samples(path, [1, 0, 0, 0])
    root = samples(rig.pose.bones["Hips"].path_from_id("location"), [0, 0, 0])
    locations = {b.name: [] for b in points}
    axes = {b.name: [] for b in points}
    for frame_index, translation in enumerate(root):
        transforms = {}

        def matrix(b):
            if b.name not in transforms:
                transform = b.matrix_local.copy()
                if b.parent:
                    transform = matrix(b.parent) @ b.parent.matrix_local.inverted() @ transform
                if b.name == "Hips":
                    transform @= Matrix.Translation(Vector(translation))
                if b.name in tracks:
                    rotation = Quaternion(tracks[b.name][frame_index])
                    transform @= rotation.to_matrix().to_4x4()
                transforms[b.name] = transform
            return transforms[b.name]

        for b in points:
            world = matrix(b)
            center = world @ Vector((0, b.length * 0.5, 0))
            locations[b.name].append(center[:])
            axes[b.name].append(np.array(world.to_3x3()).T)
    return {b.name: (np.array(locations[b.name]), np.array(axes[b.name])) for b in points}


def response(positions, axes, loop, fps, frequency, damping, limit):
    """Integrate in rig space. Constrain the mass in the moving local ellipsoid."""
    count = len(positions) - 1
    if loop:
        path = np.tile(positions[:-1], (4, 1))
    else:
        path = np.vstack([positions[0], positions[0], positions])
    a = np.diff(path, n=2, axis=0, prepend=[path[0], path[0]]) * fps ** 2
    acceleration = (np.roll(a, 1, axis=0) + 2 * a + np.roll(a, -1, axis=0)) * 0.25
    if loop:
        acceleration[-1] = (a[-2] + 2 * a[-1] + a[-count]) * 0.25
    else:
        acceleration[0] = 0
        acceleration[-1] = a[-1]
    position = np.zeros(3)
    velocity = np.zeros(3)
    radii = limit * np.array([1.0, 0.48, 1.0])
    omega = tau * frequency
    steps = int(np.ceil(120.0 / fps))
    dt = 1.0 / (fps * steps)
    offsets = []
    for j, force in enumerate(acceleration):
        basis = axes[j % count if loop else max(0, j - 2)]
        for _ in range(steps):
            velocity += (-0.65 * force - omega**2 * position - 2 * damping * omega * velocity) * dt
            position += velocity * dt
            local = basis @ position
            stretch = np.linalg.norm(local / radii)
            if stretch > 1.0:
                position /= stretch
                normal = basis.T @ (local / radii**2)
                normal /= np.linalg.norm(normal)
                velocity -= 1.08 * max(0, velocity.dot(normal)) * normal
        offsets.append(position.copy())
    take = offsets[-count:] + [offsets[-count]] if loop else offsets[-count-1:]
    result = np.einsum("ijk,ik->ij", axes, take)
    if loop:
        result[-1] = result[0]
    return result.astype("f")


def rebake(rig):
    source = rig.animation_data.action
    start, end = map(round, source.frame_range)
    times = list(range(start, end + 1))
    render = bpy.context.scene.render
    fps = render.fps / render.fps_base
    tracks = sample_motion(rig, source, times)
    motion = {name: response(p, axes, source.use_cyclic, fps, *MATERIALS[name.split(".")[1]])
              for name, (p, axes) in tracks.items()}
    action = source.copy()
    action.name = source.name + " · Secondary motion"
    action.use_fake_user = True
    for name, offsets in motion.items():
        path = rig.pose.bones[name].path_from_id("location")
        for i in range(3):
            channel = action.fcurves.find(path, index=i)
            if channel:
                channel.keyframe_points.clear()
            else:
                channel = action.fcurves.new(path, index=i, action_group=name)
            channel.keyframe_points.add(len(times))
            pairs = np.column_stack((times, offsets[:, i])).astype("f")
            channel.keyframe_points.foreach_set("co", pairs.ravel())
            for point in channel.keyframe_points:
                point.interpolation = "LINEAR"
            channel.update()
    rig.animation_data.action = action
    bpy.context.view_layer.update()
    print("Recalculated", action.name, len(motion), "secondary bones at", fps, "fps")
    return action


if __name__ == "__main__":
    rebake(bpy.context.active_object)
