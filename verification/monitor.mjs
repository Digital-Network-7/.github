// Consume only the temporary monitoring and directory responses from the Server integration test.
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { createRequire } from 'node:module'
import { resolve } from 'node:path'
import { pathToFileURL } from 'node:url'

const [webRoot, miniRoot, response, directory] = process.argv.slice(2)
const requireWeb = createRequire(resolve(webRoot, 'package.json'))
const requireMini = createRequire(resolve(miniRoot, 'package.json'))
const { createServer } = await import(pathToFileURL(requireWeb.resolve('vite')))
const mini = requireMini('./dist/core/assets.js')
const monitor = requireMini('./dist/core/monitor.js')
// Vite loads the actual client TypeScript in memory. No listener, SDK or browser profile.
const vite = await createServer({
  root: webRoot, configFile: false, envFile: false, logLevel: 'silent',
  server: { middlewareMode: true, hmr: false, watch: null },
  optimizeDeps: { noDiscovery: true, include: [] },
})
try {
  const { devices, standbyList, standbyStatus } = await vite.ssrLoadModule('/src/agent/wire.ts')
  const { reportSchema } = await vite.ssrLoadModule('/src/agent/monitor/model.ts')
  const { basisPoints } = await vite.ssrLoadModule('/src/agent/values.ts')
  const data = JSON.parse(await readFile(response, 'utf8'))
  const webList = devices.parse(data.devices)
  const miniList = mini.agents(data.devices)
  assert.deepEqual(webList, miniList)
  assert.equal(webList.items.length, 2)
  assert.equal(data.reports.length, 2)
  const seen = new Set()
  for (const raw of data.reports) {
    const device = webList.items.find(item => item.agent_id === raw.agent_id)
    assert.ok(device && device.online && device.device_id === raw.device_id)
    const web = reportSchema.parse(raw)
    const mobile = monitor.report(JSON.stringify(raw), device, 'hour', null)
    assert.equal(mobile.revision, web.revision)
    assert.deepEqual(mobile.rule, web.policy)
    assert.ok(mobile.capable && mobile.online && mobile.rule.enabled)
    assert.equal(mobile.events.active.length, 0)
    const point = web.history.points.at(-1)
    const entry = mobile.history.items.at(-1)
    const { network, memory } = device.metrics
    const used = BigInt(memory.total_bytes) - BigInt(memory.available_bytes)
    assert.equal(basisPoints(used, memory.total_bytes), 7999)
    assert.equal(point.memory_bp, 7999)
    assert.equal(entry.memory, 7999)
    assert.equal(entry.rx, point.receive_bps)
    assert.equal(entry.tx, point.send_bps)
    assert.equal(entry.rx, network.receive_bps ?? null)
    assert.equal(entry.tx, network.send_bps ?? null)
    assert.notEqual(entry.rx === null, entry.tx === null)
    seen.add(entry.rx === null ? 'send' : 'receive')
  }
  assert.deepEqual(seen, new Set(['receive', 'send']))
  const pages = JSON.parse(await readFile(directory, 'utf8'))
  assert.deepEqual(pages.map(page => page.devices.items.length), [128, 128, 1])
  const { decodeList } = await vite.ssrLoadModule('/src/api/wire.ts')
  let anchor = ''
  const ids = new Set()
  for (const [index, page] of pages.entries()) {
    const list = decodeList(JSON.stringify(page.devices), devices)
    const routes = decodeList(JSON.stringify(page.routes), standbyList)
    const details = decodeList(JSON.stringify(page.details), standbyList)
    assert.equal(details.next_cursor, list.next_cursor)
    assert.equal(details.items.length, list.items.length)
    const portable = mini.agents(page.devices, anchor)
    assert.deepEqual(list, portable)
    assert.deepEqual(routes, page.routes)
    assert.equal(routes.next_cursor, list.next_cursor)
    assert.deepEqual(mini.withRoutes(portable.items, page.routes, anchor), list.items)
    assert.deepEqual(mini.withRoutes(portable.items, page.details, anchor), list.items)
    for (const [i, row] of list.items.entries()) {
      assert.ok(!row.online && row.device_id > anchor)
      assert.equal(standbyStatus(row, routes), undefined)
      assert.equal(standbyStatus(row, details), undefined)
      assert.deepEqual(details.items[i], { ...routes.items[i], phase: 'idle' })
      assert.deepEqual(routes.items[i], { device_id: row.device_id, agent_id: row.agent_id, ready: false })
      ids.add(row.device_id)
      anchor = row.device_id
    }
    assert.equal(list.next_cursor, index < 2 ? anchor : undefined)
  }
  assert.equal(ids.size, 257)
} finally {
  await vite.close()
}
