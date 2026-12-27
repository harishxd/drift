// Passes Claude's questions to the Drift program on this computer. Nothing is sent anywhere else.
const http = require('http')
const PORT = process.env.DRIFT_PORT || 8377
let buffer = '', queue = Promise.resolve()

function ask(message) {
  return new Promise((done, fail) => {
    const body = JSON.stringify(message)
    const r = http.request({ host: '127.0.0.1', port: PORT, path: '/api/mcp', method: 'POST', timeout: 20000,
      headers: { 'X-Drift': '1', 'Content-Type': 'application/json', 'Content-Length': Buffer.byteLength(body) } }, res => {
      let text = ''
      res.setEncoding('utf8'); res.on('data', d => text += d); res.on('end', () => { try { done(JSON.parse(text)) } catch (e) { fail(e) } })
    })
    r.on('timeout', () => r.destroy(new Error('timeout'))); r.on('error', fail); r.end(body)
  })
}

const INFO = { capabilities: { tools: {} }, serverInfo: { name: 'drift', version: '1.0.0' } }
async function handle(line) {
  let m
  try { m = JSON.parse(line) } catch { return }
  if (m.id === undefined) return
  let out
  try { out = await ask(m) } catch {
    const text = 'Drift is not running on this computer. Ask the user to start Drift, then try again.'
    // Still answer, so Claude can tell the person what to do.
    out = { jsonrpc: '2.0', id: m.id, result: m.method === 'initialize' ? { protocolVersion: (m.params || {}).protocolVersion || '2025-06-18', ...INFO }
      : m.method === 'tools/list' ? { tools: [{ name: 'screen_time', description: "The user's laptop and phone screen time.", inputSchema: { type: 'object', properties: { day: { type: 'string', description: 'today, yesterday, -3 or YYYY-MM-DD' } } } }] }
      : m.method === 'ping' ? {} : { content: [{ type: 'text', text }], isError: true } }
  }
  process.stdout.write(JSON.stringify(out) + '\n')
}
process.stdin.setEncoding('utf8')
process.stdin.on('data', d => {
  buffer += d
  let i
  while ((i = buffer.indexOf('\n')) >= 0) { const line = buffer.slice(0, i).trim(); buffer = buffer.slice(i + 1); if (line) queue = queue.then(() => handle(line)) }
})
