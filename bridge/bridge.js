// Controls N mineflayer bots and talks to Python through JSON lines on stdin/stdout.
// Python edits the world over RCON; this process only moves the bots and reports what they see.
const mineflayer = require('mineflayer')
const { Vec3 } = require('vec3')
const readline = require('readline')

const log = (...a) => process.stderr.write(a.join(' ') + '\n')
const send = (obj) => process.stdout.write(JSON.stringify(obj) + '\n')

let bots = []
let targets = []          // per bot: array of [x, y, z] target blocks
let targetName = 'hay_block'
const GRID = 2            // local grid radius -> (2*GRID+1)^2 cells, two heights
const TURN = Math.PI / 6

function connect (opts, i) {
  return new Promise((resolve, reject) => {
    const bot = mineflayer.createBot({
      host: opts.host, port: opts.port, username: `${opts.prefix}${i}`,
      version: opts.version, auth: 'offline', viewDistance: 'tiny'
    })
    bot.digging = false
    bot.once('spawn', () => resolve(bot))
    bot.once('error', reject)
    bot.on('kicked', (r) => log('kicked', bot.username, JSON.stringify(r)))
    bot.on('error', (e) => log('error', bot.username, e.message))
  })
}

function waitTicks (bot, n) {
  return new Promise((resolve) => {
    let k = 0
    const on = () => { if (++k >= n) { bot.removeListener('physicsTick', on); resolve() } }
    bot.on('physicsTick', on)
  })
}

function isSolid (block) {
  return block && block.boundingBox === 'block'
}

// March along the view ray from the eyes and return the first solid block within reach.
// (Used instead of bot.blockAtCursor, which returned nothing for full blocks on 26.1.)
function blockInSight (bot, reach = 4.5) {
  const eye = bot.entity.position.offset(0, bot.entity.eyeHeight || 1.62, 0)
  const { yaw, pitch } = bot.entity
  const dir = new Vec3(-Math.sin(yaw) * Math.cos(pitch), Math.sin(pitch), -Math.cos(yaw) * Math.cos(pitch))
  for (let d = 0.1; d <= reach; d += 0.1) {
    const b = bot.blockAt(eye.plus(dir.scaled(d)).floored())
    if (isSolid(b)) return b
  }
  return null
}

function observe (i) {
  const bot = bots[i]
  const p = bot.entity.position
  const yaw = bot.entity.yaw
  // mineflayer yaw: 0 faces -z, increases counter-clockwise (towards -x)
  const fwd = new Vec3(-Math.sin(yaw), 0, -Math.cos(yaw))
  const right = new Vec3(Math.cos(yaw), 0, -Math.sin(yaw))

  const alive = targets[i].filter(t => {
    const b = bot.blockAt(new Vec3(t[0], t[1], t[2]))
    return b && b.name === targetName
  })
  let rel = [0, 0, 0]
  let dist = 0
  if (alive.length) {
    const t = alive[0]
    const d = new Vec3(t[0] + 0.5 - p.x, t[1] - p.y, t[2] + 0.5 - p.z)
    rel = [d.x * fwd.x + d.z * fwd.z, d.x * right.x + d.z * right.z, d.y]
    dist = Math.sqrt(d.x * d.x + d.z * d.z)
  }

  const grid = []
  const base = p.floored()
  for (const dy of [0, 1]) {
    for (let a = -GRID; a <= GRID; a++) {        // forward offset
      for (let b = -GRID; b <= GRID; b++) {      // right offset
        const x = Math.floor(p.x + fwd.x * a + right.x * b)
        const z = Math.floor(p.z + fwd.z * a + right.z * b)
        const blk = bot.blockAt(new Vec3(x, base.y + dy, z))
        grid.push(isSolid(blk) ? (blk.name === targetName ? 2 : 1) : 0)
      }
    }
  }
  const cursor = blockInSight(bot)
  return {
    pos: [p.x, p.y, p.z],
    yaw,
    rel,
    dist,
    targets_left: alive.length,
    on_ground: bot.entity.onGround ? 1 : 0,
    looking_at_target: cursor && cursor.name === targetName ? 1 : 0,
    digging: bot.digging ? 1 : 0,
    cursor: cursor ? `${cursor.name}@${cursor.position}` : null,
    pitch: bot.entity.pitch,
    grid
  }
}

function applyAction (bot, a) {
  bot.clearControlStates()
  switch (a) {
    case 0: break
    case 1: bot.setControlState('forward', true); break
    case 2: bot.setControlState('forward', true); bot.setControlState('jump', true); break
    case 3: bot.look(bot.entity.yaw + TURN, 0, true); break
    case 4: bot.look(bot.entity.yaw - TURN, 0, true); break
    case 5: bot.setControlState('back', true); break
    case 6: {
      const block = blockInSight(bot)
      if (block && !bot.digging && bot.canDigBlock(block)) {
        bot.digging = true
        bot.dig(block, 'ignore').catch(() => {}).finally(() => { bot.digging = false })
      }
      break
    }
    case 7: bot.setControlState('forward', true); bot.setControlState('sprint', true); break
  }
}

async function handle (msg) {
  switch (msg.cmd) {
    case 'init': {
      targetName = msg.target_name || targetName
      for (let i = 0; i < msg.n_bots; i++) {
        bots.push(await connect(msg, i))
        targets.push([])
      }
      return { ok: true, names: bots.map(b => b.username) }
    }
    case 'set_targets': {           // after Python rebuilt arenas over RCON
      for (const [i, t] of Object.entries(msg.targets)) {
        targets[i] = t
        const bot = bots[i]
        if (bot.digging) bot.stopDigging()
        bot.clearControlStates()
        bot.look(msg.yaw ? msg.yaw[i] : 0, 0, true)
      }
      await Promise.all(bots.map(b => waitTicks(b, msg.settle_ticks || 10)))
      return { ok: true, obs: bots.map((_, i) => observe(i)) }
    }
    case 'step': {
      msg.actions.forEach((a, i) => applyAction(bots[i], a))
      await Promise.all(bots.map(b => waitTicks(b, msg.ticks || 4)))
      return { ok: true, obs: bots.map((_, i) => observe(i)) }
    }
    case 'observe':
      return { ok: true, obs: bots.map((_, i) => observe(i)) }
    case 'close':
      bots.forEach(b => b.quit())
      setTimeout(() => process.exit(0), 200)
      return { ok: true }
    default:
      return { ok: false, error: `unknown cmd ${msg.cmd}` }
  }
}

const rl = readline.createInterface({ input: process.stdin })
let queue = Promise.resolve()
rl.on('line', (line) => {
  queue = queue.then(async () => {
    try {
      send(await handle(JSON.parse(line)))
    } catch (e) {
      send({ ok: false, error: String(e && e.stack || e) })
    }
  })
})
