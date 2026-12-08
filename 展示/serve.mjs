// 本机静态文件服务器（无需安装依赖）：node serve.mjs
// 三维页面需要通过 http:// 打开，直接双击 html（file://）时浏览器会阻止 Cesium 的后台线程。
import { createServer } from 'node:http'
import { readFile } from 'node:fs/promises'
import { extname, join, normalize } from 'node:path'
import { fileURLToPath } from 'node:url'
import { exec } from 'node:child_process'

const dir = fileURLToPath(new URL('.', import.meta.url))
const page = '阳明公园三维地形.html'
const types = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.json': 'application/json' }

const server = createServer(async (req, res) => {
  const path = decodeURIComponent(new URL(req.url, 'http://x').pathname)
  const file = normalize(join(dir, path === '/' ? page : path))
  if (!file.startsWith(dir)) return res.writeHead(403).end()
  try {
    const body = await readFile(file)
    res.writeHead(200, { 'Content-Type': types[extname(file)] || 'application/octet-stream' }).end(body)
  } catch {
    res.writeHead(404).end('Not found')
  }
})

server.listen(0, '127.0.0.1', () => {
  const url = `http://127.0.0.1:${server.address().port}/`
  console.log(`已启动：${url}\n关闭这个窗口即可停止。`)
  const open = process.platform === 'win32' ? `start "" "${url}"` : process.platform === 'darwin' ? `open "${url}"` : `xdg-open "${url}"`
  exec(open)
})
