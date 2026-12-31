import { defineConfig } from '@playwright/test'
import path from 'node:path'

const server = process.env.QH_TEST_SERVER || ''
const attached = ['running', 'mysql', 'mq'].includes(server)
const baseURL = 'http://127.0.0.1:' + (server === 'mq' ? 18094 : server === 'mysql' ? 18091 : 18090)
const java = process.env.JAVA_HOME
  ? path.join(process.env.JAVA_HOME, 'bin', process.platform === 'win32' ? 'java.exe' : 'java')
  : 'java'
export default defineConfig({
  testDir: './tests',
  testIgnore: server === 'mq' ? [] : ['**/*.mq.spec.ts'],
  timeout: 60000,
  expect: { timeout: 8000 },
  fullyParallel: false,
  workers: 1,
  reporter: 'list',
  use: {
    baseURL,
    browserName: 'chromium',
    channel: process.env.QH_BROWSER || 'chrome',
    headless: true,
    locale: 'zh-CN',
    timezoneId: 'Asia/Shanghai',
    screenshot: 'only-on-failure',
    trace: 'retain-on-failure',
    viewport: { width: 1440, height: 960 },
  },
  webServer: attached
    ? undefined
    : {
        command:
          '"' +
          java +
          '" -jar ../target/qinghe-mall.jar --server.address=127.0.0.1 --server.port=18090 "--spring.datasource.url=jdbc:h2:mem:webcheck;MODE=MySQL;DATABASE_TO_LOWER=TRUE;LOCK_TIMEOUT=10000" --spring.profiles.active=webtest --spring.datasource.username=sa --spring.datasource.password= --mall.uploads=../target/web-uploads --mall.demo=true --mall.redis=false --mall.async-orders=false',
        url: baseURL + '/api/public/catalog',
        timeout: 65000,
        reuseExistingServer: false,
      },
})
