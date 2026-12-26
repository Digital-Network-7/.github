// The real Server test recorded both representations at the same transition.
// Use the shipped decoders without starting a browser, SDK or network listener.
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { createRequire } from 'node:module'
import { resolve } from 'node:path'
import { pathToFileURL } from 'node:url'

const [web, mini, admin, path] = process.argv.slice(2)
const frames = JSON.parse(await readFile(path, 'utf8'))
const mobile = createRequire(resolve(mini, 'package.json'))('./dist/core/assets.js')
const steps = [
  'idle', 'idle', 'waiting', 'confirming', 'ready',
  'offered', 'switching', 'ready', 'waiting', 'idle',
]
assert.equal(frames.length, steps.length)

async function withModule(root, file, run) {
  const require = createRequire(resolve(root, 'package.json'))
  const { createServer } = await import(pathToFileURL(require.resolve('vite')))
  const server = await createServer({
    root, configFile: false, envFile: false, logLevel: 'silent',
    server: { middlewareMode: true, hmr: false, watch: null },
    optimizeDeps: { noDiscovery: true, include: [] },
  })
  try {
    await run(await server.ssrLoadModule(file))
  } finally {
    await server.close()
  }
}

await withModule(web, '/src/agent/wire.ts', ({ devices, standbyList, standbyPhase, standbyStatus }) => {
  for (const [index, frame] of frames.entries()) {
    const phase = steps[index]
    const online = index > 0 && index < frames.length - 1
    const ready = phase === 'ready'
    const list = devices.parse(frame.devices)
    const portable = mobile.agents(frame.devices)
    assert.deepEqual(list, portable)
    assert.equal(list.items.length, 1)
    const [device] = list.items
    assert.equal(device.online, online)
    const plain = standbyList.parse(frame.legacy)
    const details = standbyList.parse(frame.routes)
    assert.deepEqual(details.items, [{ ...plain.items[0], phase }])
    assert.equal(plain.items[0].ready, ready)
    assert.equal(standbyPhase(device, details), online ? phase : undefined)
    assert.equal(standbyStatus(device, details), online ? ready : undefined)
    assert.equal(standbyStatus(device, plain), online ? ready : undefined)
    const [old] = mobile.withRoutes(portable.items, frame.legacy)
    const [item] = mobile.withRoutes(portable.items, frame.routes)
    assert.equal(old.phase, undefined)
    assert.equal(old.standby, online ? ready : undefined)
    assert.equal(item.phase, online ? phase : undefined)
    assert.equal(item.standby, old.standby)
  }
  // Same device ID, different installation. A reply from the old one
  // must not change an online replacement's status or vice versa.
  const last = frames.at(-1)
  const old = frames[7]
  const [device] = devices.parse(old.devices).items
  const [replacement] = devices.parse(last.devices).items
  assert.equal(device.device_id, replacement.device_id)
  assert.notEqual(device.agent_id, replacement.agent_id)
  assert.equal(standbyPhase(device, standbyList.parse(last.routes)), undefined)
  assert.deepEqual(mobile.withRoutes([device], last.routes), [device])
})

await withModule(admin, '/src/api.ts', async ({ api }) => {
  const original = globalThis.fetch
  try {
    for (const [index, frame] of frames.entries()) {
      const phase = steps[index]
      for (const value of [frame.original, frame.report]) {
        let requests = 0
        globalThis.fetch = async (url, options) => {
          assert.equal(url, '/admin/v1/overview/placements')
          assert.equal(options.method, 'GET')
          assert.equal(options.headers.Accept, 'application/json;profile=dn7-standby, application/json')
          requests++
          return Response.json(value)
        }
        assert.deepEqual(await api.load('placements', null), { view: 'placements', value })
        assert.equal(requests, 1)
        assert.equal(value.ready, Number(phase === 'ready'))
      }
      assert.equal(frame.original.pending, undefined)
      const counts = { waiting: 0, offered: 0, confirming: 0, switching: 0 }
      if (Object.hasOwn(counts, phase)) counts[phase]++
      assert.deepEqual(frame.report.pending, counts)
    }
  } finally {
    globalThis.fetch = original
  }
})
