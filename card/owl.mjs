import { writeFileSync } from 'node:fs'

const GRID = 50
const FRAMES = 36
const HALF_VIEW = 1.6
const CENTRE_HEIGHT = 1.375
const CAMERA_TILT = 0.2
const BODY_TURN = -0.12
const EYE_HEIGHT = 1.84
const SHADES = 5
const BLINK_FRAMES = [4, 33]
const NECK = [0, 1.4, 0]
const LENS_DEPTH = 0.86
const SHOULDER = [0.62, 1.3, 0.02]
const WING_TIP = [0.52, 0.06, 0]
const WING_FEATHERS = [
  { root: 0.38, angle: 0.08, length: 0.52 },
  { root: 0.34, angle: -0.6, length: 0.6 },
  { root: 0.2, angle: -1.12, length: 0.62 },
]
const EMPTY = '.'
const SCAN_NOD = 0.3
const BOW_STEPS = [0.16, 0.5, 0.84]
const SCAN_REACH = 0.5
const AIM_COUNT = 15
const MATERIALS = ['feather', 'wing', 'down', 'iris', 'pupil', 'glint', 'beak', 'branch', 'leaf', 'glasses', 'rivet', 'lens']
const SYMBOLS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789'

const { hypot, min, max, abs, sin, cos, floor, PI } = Math

const subtract = (a, b) => a.map((value, axis) => value - b[axis])
const normalise = (vector) => vector.map((value) => value / hypot(...vector))
const mirror = ([x, y, z]) => [abs(x), y, z]

const turn = ([x, y, z], angle) => [x * cos(angle) - z * sin(angle), y, x * sin(angle) + z * cos(angle)]

const nod = ([x, y, z], angle) => [x, y * cos(angle) + z * sin(angle), z * cos(angle) - y * sin(angle)]

const land = ([x, y, z], pose) => [x, y - pose.lift, z]

const toHead = (scene, pose) => nod(subtract(turn(land(scene, pose), -pose.headTurn), NECK), pose.headNod).map((value, axis) => value + NECK[axis])

const ellipsoid = (point, centre, radii) => {
  const offset = subtract(point, centre)
  const scaled = hypot(...offset.map((value, axis) => value / radii[axis]))
  const gradient = hypot(...offset.map((value, axis) => value / radii[axis] ** 2))
  return gradient < 1e-6 ? -min(...radii) : (scaled * (scaled - 1)) / gradient
}

const leaningEllipsoid = (point, centre, radii, angle) => {
  const [x, y, z] = subtract(point, centre)
  return ellipsoid([x, y * cos(angle) + z * sin(angle), z * cos(angle) - y * sin(angle)], [0, 0, 0], radii)
}

const cone = (point, start, end, startRadius, endRadius) => {
  const offset = subtract(point, start)
  const axis = subtract(end, start)
  const projection = offset.reduce((sum, value, index) => sum + value * axis[index], 0)
  const along = max(0, min(1, projection / hypot(...axis) ** 2))
  return hypot(...offset.map((value, index) => value - axis[index] * along)) - startRadius - (endRadius - startRadius) * along
}

const capsule = (point, start, end, radius) => cone(point, start, end, radius, radius)

const blend = (a, b, width) => min(a, b) - (max(width - abs(a - b), 0) ** 2 / width) * 0.25

const lensHeight = (y) => y - EYE_HEIGHT - 0.01

const lensOutline = ([x, y]) => {
  const height = lensHeight(y)
  const corner = 0.17
  const outsideX = abs(x - 0.42) - (0.35 + 0.1 * height) + corner
  const outsideY = abs(height) - 0.345 + corner
  return hypot(max(outsideX, 0), max(outsideY, 0)) + min(max(outsideX, outsideY), 0) - corner
}

const lensRim = ([x, y, z]) => hypot(lensOutline([x, y]), z - 0.92 + 0.2 * x * x) - (lensHeight(y) > 0.2 ? 0.052 : 0.036)

const knock = ([x, y, z], pose) => {
  const height = y - EYE_HEIGHT - pose.glassesLift
  const { glassesTilt: angle } = pose
  return [x * cos(angle) + height * sin(angle), EYE_HEIGHT + height * cos(angle) - x * sin(angle), z]
}

const glasses = (head) => {
  const side = mirror(head)
  return min(
    lensRim(side),
    capsule(head, [-0.1, EYE_HEIGHT + 0.14, 0.92], [0.1, EYE_HEIGHT + 0.14, 0.92], 0.045),
    capsule(side, [0.79, EYE_HEIGHT + 0.2, 0.74], [0.87, EYE_HEIGHT + 0.14, -0.1], 0.06),
  )
}

const openWing = (bodySide, raise, shoulder = SHOULDER) => {
  const [x, y, z] = subtract(bodySide, shoulder)
  const along = x * cos(raise) + y * sin(raise)
  const across = y * cos(raise) - x * sin(raise)
  const leadingEdge = cone([along, across, z], [0, 0, 0], WING_TIP, 0.16, 0.12)
  const feathers = WING_FEATHERS.map(({ root, angle, length }) => {
    const outwards = (along - root) * cos(angle) + across * sin(angle)
    const sideways = across * cos(angle) - (along - root) * sin(angle)
    return ellipsoid([outwards, sideways, z], [length / 2, 0, 0], [length / 2, 0.155, 0.13])
  })
  return feathers.reduce((wing, feather) => blend(wing, feather, 0.04), leadingEdge)
}

const foldedWing = (bodySide) => leaningEllipsoid(bodySide, [0.76, 0.98, -0.1], [0.17, 0.58, 0.46], 0.15)

const wingOf = (body, bodySide, pose) => {
  const isAdjustingGlasses = pose.adjust !== undefined && body[0] > 0
  if (isAdjustingGlasses) return openWing(bodySide, pose.adjust.raise, [SHOULDER[0], SHOULDER[1], pose.adjust.depth])
  return pose.wingRaise === undefined ? foldedWing(bodySide) : openWing(bodySide, pose.wingRaise)
}

const surfaces = (scene, pose) => {
  const body = land(scene, pose)
  const head = toHead(scene, pose)
  const bodySide = mirror(body)
  const headSide = mirror(head)
  const worn = knock(head, pose)
  const irisRadii = pose.surprised ? [0.3, 0.32, 0.12] : [0.255, pose.blinking ? 0.045 : 0.27, 0.12]
  const glintRadii = pose.surprised ? [0.04, 0.04, 0.06] : [0.075, 0.075, 0.06]
  const torso = blend(ellipsoid(body, [0, 0.98, -0.02], [0.8, 0.82, 0.72]), ellipsoid(head, [0, 1.82, 0.02], [0.88, 0.7, 0.72]), 0.3)
  const visible = [
    ['feather', min(torso, cone(headSide, [0.55, 2.3, 0.05], [0.74, 2.62, 0.05], 0.17, 0.05))],
    ['wing', wingOf(body, bodySide, pose)],
    ['down', ellipsoid(headSide, [0.37, EYE_HEIGHT, 0.5], [0.38, 0.4, 0.27])],
    ['iris', ellipsoid(headSide, [0.39, EYE_HEIGHT, 0.7], irisRadii)],
    ['beak', cone(head, [0, 1.68, 0.76], [0, 1.52, 0.94], 0.1, 0.03)],
    ['beak', ellipsoid(bodySide, [0.27, 0.24, 0.3], [0.16, 0.08, 0.16])],
    ['branch', min(capsule(scene, [-1.05, 0.1, 0], [1.05, 0.1, 0], 0.13), capsule(scene, [0.6, 0.15, 0], [0.95, 0.5, 0.1], 0.07))],
    ['leaf', min(leaningEllipsoid(scene, [1.02, 0.62, 0.14], [0.1, 0.2, 0.07], 0.3), ellipsoid(scene, [-0.95, 0.3, 0.06], [0.17, 0.07, 0.1]))],
    ['glasses', glasses(worn)],
    ['rivet', ellipsoid(mirror(worn), [0.76, EYE_HEIGHT + 0.22, 0.84], [0.04, 0.04, 0.05])],
  ]
  const eyesFaceViewer = cos(pose.headTurn) > 0.35
  if (eyesFaceViewer && !pose.blinking) {
    visible.push(['glint', min(...[-0.45, 0.31].map((x) => ellipsoid(head, [x, EYE_HEIGHT + 0.09, 0.82], glintRadii)))])
  }
  return visible
}

const nearestSurface = (point, pose) => surfaces(point, pose).reduce((nearest, surface) => (surface[1] < nearest[1] ? surface : nearest))

const isSpot = ([x, y]) => {
  const row = y * 15 + 1
  return sin(row) > 0.35 && sin(x * 15 + (floor(row / (2 * PI)) % 2) * PI) > 0.1
}

const toScene = ([x, y, z]) => {
  const [turnedX, tiltedY, turnedZ] = turn([x, y * cos(CAMERA_TILT) + z * sin(CAMERA_TILT), z * cos(CAMERA_TILT) - y * sin(CAMERA_TILT)], -BODY_TURN)
  return [turnedX, tiltedY + CENTRE_HEIGHT, turnedZ]
}

const TOWARDS_VIEWER = subtract(toScene([0, 0, 1]), toScene([0, 0, 0]))

const isSeenThroughLens = (point, pose) => {
  const head = toHead(point, pose)
  const direction = subtract(toHead(point.map((value, axis) => value + TOWARDS_VIEWER[axis]), pose), head)
  const distance = (LENS_DEPTH - head[2]) / direction[2]
  return distance > 0 && lensOutline(mirror(head.map((value, axis) => value + direction[axis] * distance))) < 0
}

const paint = (point, material, pose) => {
  if (material === 'iris') {
    const [x, y] = mirror(toHead(point, pose))
    return pose.blinking || hypot(x - 0.39, y - EYE_HEIGHT) < (pose.surprised ? 0.13 : 0.19) ? 'pupil' : 'iris'
  }
  const [x, y, z] = land(point, pose)
  const onBelly = z > 0.3 && y < 1.4 && abs(x) < 0.55
  return material === 'feather' && onBelly && !isSpot([x, y]) ? 'down' : material
}

const findHit = (x, y, pose) => {
  for (let depth = 3.2, step = 0; step < 90 && depth > -3.2; step++) {
    const point = toScene([x, y, depth])
    const [material, distance] = nearestSurface(point, pose)
    if (distance < 0.012) return { point, material }
    depth -= max(distance * 0.8, 0.008)
  }
  return undefined
}

const surfaceNormal = (point, pose) => {
  const nudge = (axis, amount) => nearestSurface(point.map((value, index) => value + (index === axis ? amount : 0)), pose)[1]
  return normalise([0, 1, 2].map((axis) => nudge(axis, 0.01) - nudge(axis, -0.01)))
}

const LIGHT = turn(normalise([-0.55, 0.75, 0.75]), -BODY_TURN)

const castRay = (row, column, pose) => {
  const x = ((column + 0.5) / (GRID / 2) - 1) * HALF_VIEW
  const y = (1 - (row + 0.5) / (GRID / 2)) * HALF_VIEW
  return findHit(x, y, pose)
}

const symbolFor = (point, material, pose) => {
  const facing = surfaceNormal(point, pose).reduce((sum, value, axis) => sum + value * LIGHT[axis], 0)
  const shade = min(SHADES - 1, floor(max(0, facing) * SHADES))
  return SYMBOLS[MATERIALS.indexOf(material) * SHADES + shade]
}

const renderCell = (row, column, pose) => {
  const hit = castRay(row, column, pose)
  return hit === undefined ? EMPTY : symbolFor(hit.point, paint(hit.point, hit.material, pose), pose)
}

const renderGlowCell = (row, column, pose) => {
  const hit = castRay(row, column, pose)
  if (hit === undefined || hit.point[1] < NECK[1]) return EMPTY
  const isTinted = ['iris', 'down', 'feather'].includes(paint(hit.point, hit.material, pose)) && isSeenThroughLens(hit.point, pose)
  return isTinted ? symbolFor(hit.point, 'lens', pose) : EMPTY
}

const ease = (progress) => progress * progress * (3 - 2 * progress)

const headTurnAt = (frame) => {
  if (frame < 9 || frame > 30) return 0
  if (frame < 17) return ease((frame - 8) / 9) * PI
  if (frame < 21) return PI
  return PI + ease((frame - 20) / 11) * PI
}

const render = (pose, cell) =>
  Array.from({ length: GRID }, (_, row) => Array.from({ length: GRID }, (_, column) => cell(row, column, pose)).join('')).join('\n')

const REST = { headTurn: 0, headNod: 0, lift: 0, glassesLift: 0, glassesTilt: 0, blinking: false, surprised: false }

const idlePoses = Array.from({ length: FRAMES }, (_, frame) => ({ ...REST, headTurn: headTurnAt(frame), blinking: BLINK_FRAMES.includes(frame) }))
const SCARED = { ...REST, headTurn: -0.12, surprised: true }
const CROOKED = { glassesLift: -0.05, glassesTilt: 0.2 }
const startle = [
  { ticks: 1, pose: { ...SCARED, lift: 0.03, wingRaise: -0.85, glassesLift: 0.03 } },
  { ticks: 1, pose: { ...SCARED, lift: 0.1, wingRaise: -0.2, glassesLift: 0.12, glassesTilt: -0.04 } },
  { ticks: 1, pose: { ...SCARED, lift: 0.15, wingRaise: 0.25, glassesLift: 0.24, glassesTilt: -0.1 } },
  { ticks: 2, pose: { ...SCARED, lift: 0.15, wingRaise: 0.4, glassesLift: 0.34, glassesTilt: -0.16 } },
  { ticks: 1, pose: { ...SCARED, lift: 0.08, wingRaise: 0.2, glassesLift: 0.28, glassesTilt: -0.06 } },
  { ticks: 2, pose: { ...SCARED, wingRaise: -0.3, glassesLift: 0.12, glassesTilt: 0.08 } },
  { ticks: 1, pose: { ...SCARED, ...CROOKED, wingRaise: 0 } },
  { ticks: 2, pose: { ...SCARED, ...CROOKED, wingRaise: 0.28 } },
  { ticks: 1, pose: { ...SCARED, ...CROOKED, wingRaise: 0 } },
  { ticks: 1, pose: { ...SCARED, ...CROOKED, wingRaise: -0.5 } },
  { ticks: 1, pose: { ...SCARED, ...CROOKED, wingRaise: -0.95 } },
  { ticks: 3, pose: { ...SCARED, ...CROOKED } },
  { ticks: 1, pose: { ...SCARED, ...CROOKED, adjust: { raise: 0.45, depth: 0.3 } } },
  { ticks: 2, pose: { ...SCARED, ...CROOKED, adjust: { raise: 1.2, depth: 0.55 } } },
  { ticks: 1, pose: { ...REST, headTurn: -0.1, glassesTilt: 0.08, adjust: { raise: 1.25, depth: 0.58 } } },
  { ticks: 1, pose: { ...REST, headTurn: -0.1, adjust: { raise: 1.25, depth: 0.58 } } },
  { ticks: 1, pose: { ...REST, headTurn: -0.1, adjust: { raise: 0.4, depth: 0.3 } } },
  { ticks: 3, pose: { ...REST, headTurn: -0.1 } },
]
const bowPoses = BOW_STEPS.map((depth) => ({ ...REST, headNod: SCAN_NOD * depth }))
const aimPoses = Array.from({ length: AIM_COUNT }, (_, index) => ({
  ...REST,
  headTurn: SCAN_REACH * (1 - (2 * index) / (AIM_COUNT - 1)),
  headNod: SCAN_NOD,
}))

const [idle, startled, bow, aims] = [idlePoses, startle.map(({ pose }) => pose), bowPoses, aimPoses].map((poses) => poses.map((pose) => render(pose, renderCell)))
const drawings = [...new Set([...idle, ...startled, ...bow, ...aims])]
const indexOf = (drawing) => drawings.indexOf(drawing)
const glows = [REST, startle.at(-1).pose, ...bowPoses, ...aimPoses].map((pose) => [
  indexOf(render(pose, renderCell)),
  render(pose, renderGlowCell).split('\n'),
])

const owl = {
  materials: MATERIALS,
  shades: SHADES,
  symbols: SYMBOLS,
  idle: idle.map(indexOf),
  startle: startle.flatMap(({ ticks }, index) => Array(ticks).fill(indexOf(startled[index]))),
  bow: bow.map(indexOf),
  aims: aims.map(indexOf),
  drawings: drawings.map((drawing) => drawing.split('\n')),
  glows: Object.fromEntries(glows),
}

writeFileSync(new URL('owl.json', import.meta.url), JSON.stringify(owl, null, 1) + '\n')
