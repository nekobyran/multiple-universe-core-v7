//! Coupled particle chains for Character Studio. SI units, right handed Y up.
//! The Blender front end supplies animated joint anchors in rest axes.
use std::io::{self, Read, Write};
use std::ops::{Add, Div, Mul, Sub};

#[derive(Copy, Clone, Debug, Default)]
struct V(f32, f32, f32);
impl Add for V {
    type Output = V;
    fn add(self, v: V) -> V {
        V(self.0 + v.0, self.1 + v.1, self.2 + v.2)
    }
}
impl Sub for V {
    type Output = V;
    fn sub(self, v: V) -> V {
        V(self.0 - v.0, self.1 - v.1, self.2 - v.2)
    }
}
impl Mul<f32> for V {
    type Output = V;
    fn mul(self, s: f32) -> V {
        V(self.0 * s, self.1 * s, self.2 * s)
    }
}
impl Div<f32> for V {
    type Output = V;
    fn div(self, s: f32) -> V {
        self * (1.0 / s)
    }
}
impl V {
    fn dot(self, v: V) -> f32 {
        self.0 * v.0 + self.1 * v.1 + self.2 * v.2
    }
    fn norm(self) -> f32 {
        self.dot(self).sqrt()
    }
    fn lerp(self, v: V, t: f32) -> V {
        self + (v - self) * t
    }
    fn unit(self, fallback: V) -> V {
        let n = self.norm();
        if n > 1e-8 {
            self / n
        } else {
            fallback
        }
    }
}
struct Joint {
    parent: i32,
    mass: f32,
    stiffness: f32,
    damping: f32,
    gravity: f32,
    radius: f32,
    angle: f32,
    inertia: f32,
    mask: u32,
}
struct Link {
    a: usize,
    b: usize,
    rest: f32,
    rate: f32,
}
struct Sphere {
    radius: f32,
    mask: u32,
}
struct Frame {
    origins: Vec<V>,
    ends: Vec<V>,
    centers: Vec<V>,
}
struct Model {
    joints: Vec<Joint>,
    spheres: Vec<Sphere>,
    pairs: Vec<(usize, usize)>,
    links: Vec<Link>,
    frames: Vec<Frame>,
    fps: f32,
    cyclic: bool,
}
struct Input<'a>(&'a [u8]);
impl Input<'_> {
    fn word(&mut self) -> u32 {
        let (n, rest) = self.0.split_at(4);
        self.0 = rest;
        u32::from_le_bytes(n.try_into().unwrap())
    }
    fn scalar(&mut self) -> f32 {
        f32::from_bits(self.word())
    }
    fn index(&mut self) -> usize {
        self.word() as usize
    }
    fn points(&mut self, n: usize) -> Vec<V> {
        (0..n)
            .map(|_| V(self.scalar(), self.scalar(), self.scalar()))
            .collect()
    }
    fn model(&mut self) -> Model {
        let count = self.index();
        let nf = self.index();
        let ns = self.index();
        let np = self.index();
        let nl = self.index();
        let fps = self.scalar();
        let cyclic = self.word() != 0;
        let joints = (0..count)
            .map(|i| {
                let parent = self.word() as i32;
                assert!(parent < i as i32);
                Joint {
                    parent,
                    mass: self.scalar(),
                    stiffness: self.scalar(),
                    damping: self.scalar(),
                    gravity: self.scalar(),
                    radius: self.scalar(),
                    angle: self.scalar(),
                    inertia: self.scalar(),
                    mask: self.word(),
                }
            })
            .collect();
        let spheres = (0..ns)
            .map(|_| Sphere {
                radius: self.scalar(),
                mask: self.word(),
            })
            .collect();
        let pairs = (0..np).map(|_| (self.index(), self.index())).collect();
        let links = (0..nl)
            .map(|_| Link {
                a: self.index(),
                b: self.index(),
                rest: self.scalar(),
                rate: self.scalar(),
            })
            .collect();
        let frames = (0..nf)
            .map(|_| Frame {
                origins: self.points(count),
                ends: self.points(count),
                centers: self.points(ns),
            })
            .collect();
        Model {
            joints,
            spheres,
            pairs,
            links,
            frames,
            fps,
            cyclic,
        }
    }
}
#[derive(Clone, Copy, Default)]
struct Point {
    p: V,
    speed: V,
    anchor: V,
    axis: V,
    length: f32,
    target: V,
    target_speed: V,
}
impl Point {
    fn constrain(&mut self, j: &Joint) {
        let dir = (self.p - self.anchor).unit(self.axis);
        let c = dir.dot(self.axis);
        let limit = j.angle.cos();
        let corrected = if c < limit {
            let normal = (dir - self.axis * c).unit(V(0., 0., 0.));
            self.axis * limit + normal * j.angle.sin()
        } else {
            dir
        };
        self.p = self.anchor + corrected * self.length;
    }
}
#[derive(Clone, Copy, Default)]
struct Contact {
    applied: f32,
    depth: f32,
    remaining: f32,
}
impl Contact {
    fn push(&mut self, d: f32) {
        self.applied += 1.;
        self.depth = self.depth.max(d);
    }
}
// Distribute corrections by inverse mass. Linked skirt gores retain their
// separation while nearby hair and collar tips can slide past one another.
fn displace(b: &mut [Point], joints: &[Joint], a: usize, k: usize, change: V) {
    let share = joints[k].mass / (joints[a].mass + joints[k].mass);
    b[a].p = b[a].p + change * share;
    b[k].p = b[k].p - change * (1. - share);
}
impl Model {
    fn simulate(&self, out: &mut Vec<u8>) {
        let n = self.joints.len();
        let nf = self.frames.len();
        let mut state = vec![Point::default(); n];
        let mut prior = vec![V::default(); n];
        let mut centers = vec![V::default(); self.spheres.len()];
        let mut body = vec![Contact::default(); n];
        let mut cross = vec![Contact::default(); self.pairs.len()];
        let mut poses = Vec::<V>::with_capacity(n * nf);
        let steps = (180. / self.fps).ceil() as usize;
        let h = 1. / (self.fps * steps as f32);
        for (i, point) in state.iter_mut().enumerate() {
            point.p = self.frames[0].ends[i];
            point.target = point.p;
            point.length = (point.p - self.frames[0].origins[i]).norm();
            assert!(point.length > 1e-5, "Zero-length joint {i}");
        }
        let warmup = if self.cyclic {
            (nf - 1) * 2
        } else {
            self.fps as usize
        };
        for it in 0..warmup + nf {
            let sample = it.saturating_sub(warmup);
            let frame = if self.cyclic { it % (nf - 1) } else { sample };
            let prev = if self.cyclic && frame == 0 && it != 0 {
                nf - 2
            } else {
                frame.saturating_sub(1)
            };
            let from = &self.frames[prev];
            let to = &self.frames[frame];
            let record = it >= warmup;
            for sub in 1..=steps {
                let t = sub as f32 / steps as f32;
                for (k, center) in centers.iter_mut().enumerate() {
                    *center = from.centers[k].lerp(to.centers[k], t);
                }
                for (i, j) in self.joints.iter().enumerate() {
                    let start = from.origins[i].lerp(to.origins[i], t);
                    let goal = from.ends[i].lerp(to.ends[i], t);
                    let x = &mut state[i];
                    x.anchor = start;
                    x.axis = (goal - start).unit(x.axis);
                    let new_speed = (goal - x.target) / h;
                    let dv = new_speed - x.target_speed;
                    x.target = goal;
                    x.target_speed = new_speed;
                    let old = x.p;
                    prior[i] = old;
                    let force = (goal - old) * j.stiffness + (new_speed - x.speed) * j.damping;
                    let accel = force / j.mass + V(0., -9.81 * j.gravity, 0.);
                    x.speed = x.speed + dv * (1. - j.inertia) + accel * h;
                    x.p = old + x.speed * h;
                }
                // Leave the final passes to non-penetration. An elastic seam
                // must not pull a contact straight back into a neighbouring panel.
                for pass in 0..18 {
                    let mut worst = 0.0_f32;
                    for l in self
                        .links
                        .iter()
                        .take(if pass < 6 { self.links.len() } else { 0 })
                    {
                        let delta = state[l.a].p - state[l.b].p;
                        let length = delta.norm();
                        let stretch = length - l.rest;
                        let change = delta.unit(V::default()) * (-stretch * l.rate);
                        displace(&mut state, &self.joints, l.a, l.b, change);
                    }
                    for (i, j) in self.joints.iter().enumerate() {
                        if j.parent >= 0 {
                            state[i].anchor = state[j.parent as usize].p
                        }
                        let x = &mut state[i];
                        x.constrain(j);
                        for (c, s) in self.spheres.iter().enumerate() {
                            if (s.mask & j.mask) == 0 {
                                continue;
                            }
                            let delta = x.p - centers[c];
                            let penetration = j.radius + s.radius - delta.norm();
                            if penetration > 0. {
                                worst = worst.max(penetration);
                                let normal = delta.unit((x.target - centers[c]).unit(x.axis));
                                x.p = x.p + normal * penetration;
                                if record && pass == 0 {
                                    body[i].push(penetration)
                                }
                            }
                        }
                    }
                    for (k, &(i, b)) in self.pairs.iter().enumerate() {
                        let diff = state[i].p - state[b].p;
                        let distance = diff.norm();
                        let min = self.joints[i].radius + self.joints[b].radius;
                        if distance < min {
                            worst = worst.max(min - distance);
                            let normal =
                                diff.unit((state[i].target - state[b].target).unit(state[i].axis));
                            displace(&mut state, &self.joints, i, b, normal * (min - distance));
                            if record && pass == 0 {
                                cross[k].push(min - distance)
                            }
                        }
                    }
                    if pass >= 6 && worst <= 0.000005 {
                        break;
                    }
                }
                for (i, j) in self.joints.iter().enumerate() {
                    if j.parent >= 0 {
                        state[i].anchor = state[j.parent as usize].p
                    }
                    let x = &mut state[i];
                    x.constrain(j);
                    x.speed = (x.p - prior[i]) / h;
                    if record && sub == steps {
                        for (c, s) in self.spheres.iter().enumerate() {
                            if (s.mask & j.mask) != 0 {
                                let gap = (x.p - centers[c]).norm();
                                body[i].remaining =
                                    body[i].remaining.max(j.radius + s.radius - gap);
                            }
                        }
                    }
                }
            }
            if record {
                for (k, &(a, b)) in self.pairs.iter().enumerate() {
                    let gap = (state[a].p - state[b].p).norm();
                    cross[k].remaining = cross[k]
                        .remaining
                        .max(self.joints[a].radius + self.joints[b].radius - gap);
                }
                for x in &state {
                    poses.push(x.p)
                }
            }
        }
        if self.cyclic {
            // The last sample is the repeated frame at the loop boundary.
            poses.copy_within(0..n, (nf - 1) * n);
        }
        for V(x, y, z) in poses {
            out.extend([x, y, z].into_iter().flat_map(f32::to_le_bytes))
        }
        for c in body.iter().chain(&cross) {
            out.extend(
                [c.applied, c.depth, c.remaining]
                    .into_iter()
                    .flat_map(f32::to_le_bytes),
            );
        }
    }
}
fn main() -> io::Result<()> {
    let mut bytes = Vec::new();
    io::stdin().read_to_end(&mut bytes)?;
    let mut input = Input(&bytes);
    let rig = input.model();
    assert!(input.0.is_empty(), "Unexpected trailing simulation records");
    let mut out = Vec::new();
    rig.simulate(&mut out);
    io::stdout().write_all(&out)
}
