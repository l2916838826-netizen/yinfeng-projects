# 青禾市集依赖与安装

[项目主页](README.md) · [配置与接口](docs/开发与验收.md)

## 依赖文件

| 文件 | 用途 |
| --- | --- |
| [pom.xml](pom.xml) | Java 依赖、Spring Boot 父工程、Java 编译目标和 Maven 打包配置 |
| [maven-dependency-tree.txt](docs/maven-dependency-tree.txt) | Maven 实际解析的直接与传递依赖，含版本和作用域 |
| [package.json](web/package.json) | Vue 应用、开发工具、脚本和 pnpm 版本 |
| [pnpm-lock.yaml](web/pnpm-lock.yaml) | 前端完整依赖解析结果和下载完整性信息 |
| [application.yml](src/main/resources/application.yml) · [application-mysql.yml](src/main/resources/application-mysql.yml) | H2、MySQL、Redis、RabbitMQ、队列、回执时限和运费配置 |
| [compose.mq.yml](compose.mq.yml) · [mq.ps1](scripts/mq.ps1) | 双实例启动、三种中间件、健康检查和停止命令 |
| [Windows 依赖校验与解压](scripts/prepare-mq-windows.ps1) · [Windows 启停脚本](scripts/windows-mq.ps1) | 可选的本机中间件运行方式，包含固定的 ZIP 文件名和 SHA-256 校验值 |
| [check-mq.mjs](scripts/check-mq.mjs) | 双实例抢库存、重试、重复取消回补验收，只使用 Node.js 标准库 |
| [schema.sql](src/main/resources/schema.sql) · [products.json](src/main/resources/seed/products.json) | 初次运行时自动建表并写入示例商品 |

构建时从 Maven 仓库与 npm 注册表获取依赖。仓库中无需存放 `node_modules`、本地 Maven 缓存、数据库文件或可执行 JAR。要更新依赖，请同步维护清单、锁文件和测试结果。

## 环境准备

| 工具 | 环境要求 | 本次验证 | 使用阶段 |
| --- | --- | --- | --- |
| JDK | 17 或更高 | 25.0.5.1 | Java 编译和运行，编译目标为 Java 17 |
| Maven | 3.9 或更高 | 3.10.2 | 解析 Java 依赖、测试、生成 JAR |
| Node.js | 22.13 或更高 | 24.24.0 | 前端构建，建议使用 24.x |
| pnpm | 11.25.0 | 11.25.0 | 按锁文件安装前端依赖 |
| Chrome 或 Edge | 支持现代浏览器 API | Chrome | 访问网页和运行可选的 Playwright 测试 |

请配置 `JAVA_HOME` 和命令搜索路径。安装 Node.js 后，如尚未安装 pnpm，可执行 `npm install --global pnpm@11.25.0`。在命令行运行 `java -version`、`mvn -version`、`node -v`、`pnpm -v` 确认工具版本。

**单机版运行只需 Java 17+。** 已构建的 JAR 内含网页、内嵌 Tomcat 和 H2 驱动。单独切换到 MySQL 8 或启用 Redis 商品缓存时，见[配置说明](docs/开发与验收.md)。

## Windows 快速构建

在仓库根目录打开 PowerShell，首次构建需联网。

```powershell
Set-Location projects/qinghe-mall
.\build.cmd
.\start.cmd
```

[顾客商城](http://127.0.0.1:8090/)和[商家后台](http://127.0.0.1:8090/#/admin)均提供演示入口。结束后执行 `.\stop.cmd`。重新构建之前先停止同一目录下的服务。

## 双实例异步下单

运行 `.\build.cmd` 后，选用以下一种方式。完整步骤见[异步下单与防超卖](docs/异步下单与防超卖.md)。

- **Docker 模式**　使用能运行 Linux 容器的 Docker 和支持 `up --wait` 的 Compose。执行 `.\start-mq.cmd` 后，脚本生成仅供本机使用的随机凭据、启动三种中间件并等待健康检查，再依次启动两个 Java 服务。第一次需要联网拉取镜像。
- **Windows 本机模式**　可按[四个组件的下载和校验步骤](docs/异步下单与防超卖.md#windows-本机组件)进行一次准备，以后双击 `start-mq-windows.cmd`。本模式用当前用户的独立目录保存数据，无需 Docker 或系统服务。
- **已有服务**　准备独立的 MySQL 演示库、RabbitMQ 虚拟主机和 Redis。配置连接环境变量后运行 `.\start-mq.cmd -External`。手动启动 Java 时需显式设置 `MALL_ASYNC_ORDERS=true`。
- **停止**　运行 `.\stop-mq.cmd`。脚本保留数据和 `.run/mq/` 下的本机凭据，不停止外部服务。更换构建版本前先停掉旧实例。

| 组件 | Compose 镜像 | 主机回环端口 | 用途 |
| --- | --- | --- | --- |
| MySQL | `mysql:8.4.8` | 33191 | 两个进程共用订单、回执、购物车和库存 |
| RabbitMQ | `rabbitmq:4.4.2-alpine` | 15673 | 下单指令、发布确认、死信及商家提醒 |
| Redis | `redis:7.4-alpine` | 16379 | 按商品加锁，校验锁归属，缓存公开目录 |

双实例占用 18094 和 18095。Java 客户端由 Maven 安装，JAR 不包含三个服务端。开发时使用本机 MySQL 8.4.8、RabbitMQ 4.4.2 和 Redis 8.12.2 实测了两台 JVM。Compose 文件通过 `docker compose config` 检查，容器启动尚未实测。

## 手动构建

在 `projects/qinghe-mall` 中按顺序运行。适用于 Windows、macOS 和 Linux。

```sh
pnpm --dir web install --frozen-lockfile --ignore-scripts
pnpm --dir web build
mvn -B -ntp clean package
java -jar target/qinghe-mall.jar
```

前端构建生成 `web/dist`，随后 Maven 将其写入 JAR。跳过前端构建会使首页缺失。前台运行时按 Ctrl+C 停止。仅调试网页时可在后端启动后另开终端运行 `pnpm --dir web dev`。

## 主要版本

| 后端组件 | 解析版本 | 功能 |
| --- | --- | --- |
| Spring Boot | 3.5.16 | Web、请求校验、WebSocket、RabbitMQ、Redis 和测试启动器 |
| Spring MVC / 内嵌 Tomcat | 6.2.19 / 10.1.55 | HTTP 路由与本地 Web 服务 |
| MyBatis Spring Boot Starter / MyBatis | 3.0.5 / 3.5.19 | SQL 映射与持久化 |
| Spring Security Crypto | 6.5.11 | BCrypt 密码存储 |
| H2 / MySQL Connector/J | 2.3.232 / 9.7.0 | 默认文件库与可选 MySQL 数据源 |
| Spring Data Redis | 3.5.13 | MQ 模式下的库存锁，以及可独立启用的商品缓存 |
| Spring Rabbit / Spring AMQP | 3.2.12 | 队列、消费者、发布确认和消息返回 |
| RabbitMQ Java Client | 5.25.0 | AMQP 连接与传输 |
| Apache POI OOXML | 5.5.1 | 导出 Excel 工作簿 |

| 前端组件 | 锁定版本 | 功能 |
| --- | --- | --- |
| Vue / Vue Router | 3.5.48 / 4.6.5 | 页面组件与路由 |
| lucide-vue-next | 0.562.0 | 本地图标 |
| Vite / @vitejs/plugin-vue | 7.3.8 / 6.1.2 | 开发服务器与打包 |
| TypeScript / vue-tsc / @types/node | 5.9.3 / 3.4.5 / 24.19.5 | 类型检查 |
| @playwright/test | 1.66.1 | 浏览器自动化验收 |
| Prettier | 3.7.4 | 源码排版 |

## 验证与维护

构建会运行 18 项 Java 测试。以下命令可单独重跑后端测试和 8 项单机浏览器测试。浏览器测试默认在本机 18090 端口启动内存数据库实例，需要已有完整 JAR 和已安装的 Chrome。使用 Edge 可在 PowerShell 中先执行 `$env:QH_BROWSER='msedge'`。另有 [2 项真实 Redis 测试、11 项 MQ 浏览器测试及双实例并发验收](docs/异步下单与防超卖.md#复现验收)。MQ 浏览器套件包含这 8 项通用测试和 3 项专用测试。

```sh
mvn -B -ntp test
pnpm --dir web exec playwright test
```

修改 Java 依赖后，在项目目录运行下面的命令更新依赖树快照。前端依赖变动时请同时提交 `web/package.json` 与 `web/pnpm-lock.yaml`。

```sh
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree "-DoutputType=text" "-DoutputFile=docs/maven-dependency-tree.txt" "-DoutputEncoding=UTF-8" "-Dtokens=standard"
```
