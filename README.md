# Yinfeng Projects

本仓库收录两个可在本机运行的项目。蜂窝头条用于中文新闻分类和模型实验，青禾市集演示生鲜购物与商家接单的完整流程。

[环境与依赖](DEPENDENCIES.md) · [其他八个演示项目](https://github.com/l2916838826-netizen/demo) · [在线作品集](https://l2916838826-netizen.github.io/yinfeng-projects/)

## 蜂窝头条 · 中文新闻分类

[项目说明](projects/hive-news/README.md) · [独立下载](https://github.com/l2916838826-netizen/yinfeng-projects/releases/download/hive-news-v1.0.0/hive-news.zip) · [训练指南](projects/hive-news/docs/training.md) · [评测报告](projects/hive-news/docs/results.md) · [API 手册](projects/hive-news/docs/api.md)

输入标题或导入 TXT、CSV，查看十个频道的预测概率和模型分歧，复核后可导出标注数据。项目包含 Flask 服务、SQLite 历史记录、五个已训练的轻量模型和训练代码。默认 BERT Mini 在 9,871 条独立测试标题上的准确率为 **91.73%**，宏平均 F1 为 **91.72%**。

在 Windows PowerShell 中从仓库根目录启动，或在项目目录中双击 `start.bat`。

```powershell
Set-Location projects/hive-news
.\start.bat
```

启动后访问 [分类工作台](http://127.0.0.1:8765/)。本地模型无需 API 密钥。需要离线 Qwen 或 FP32 检查点时，可以[下载可选扩展](https://github.com/l2916838826-netizen/yinfeng-projects/releases/tag/hive-news-v1.0.0)。

[![蜂窝头条分类工作台与模型对比](projects/hive-news/docs/preview.png)](projects/hive-news/README.md)

## 青禾市集 · 生鲜电商平台

[项目说明](projects/qinghe-mall/README.md) · [构建与依赖](projects/qinghe-mall/DEPENDENCIES.md) · [开发与验收](projects/qinghe-mall/docs/开发与验收.md) · [商家后台预览](projects/qinghe-mall/docs/预览/经营概览.png)

顾客可以选购商品、结算与查看订单，商家可以处理订单、管理库存并查看报表。后端使用 Java、Spring Boot 和 MyBatis，前端使用 Vue 3。默认采用内嵌 H2 数据库，支付、退款与配送均为本机模拟。

另开一个 PowerShell 窗口，从仓库根目录构建并启动。

```powershell
Set-Location projects/qinghe-mall
.\build.cmd
.\start.cmd
```

打开 [顾客商城](http://127.0.0.1:8090/) 和 [商家后台](http://127.0.0.1:8090/#/admin) 体验下单与接单。结束后运行 `.\stop.cmd`。

要演示[异步下单与防超卖](projects/qinghe-mall/docs/异步下单与防超卖.md)，构建后用 Docker Compose 执行 `.\start-mq.cmd`，或[准备 Windows 组件](projects/qinghe-mall/docs/异步下单与防超卖.md#windows-本机组件)后执行 `.\start-mq-windows.cmd`。两个 Spring Boot 实例通过 RabbitMQ 分发下单请求，用 Redis 按商品加锁，在同一个 MySQL 事务里扣库存、创建订单并更新回执。附[双实例并发验收脚本](projects/qinghe-mall/scripts/check-mq.mjs)。

[![青禾市集顾客商城首页](projects/qinghe-mall/docs/预览/商城首页.png)](projects/qinghe-mall/README.md)

## 本地数据

请使用虚构资料试用。数据库、账号、上传文件、日志与 API 密钥均应留在本机。蜂窝头条只在外部模型已配置且用户确认后才会从网页发送所选新闻。有关模型、数据和素材的来源，请查看[蜂窝头条说明](projects/hive-news/licenses/NOTICE.md)与[青禾素材说明](projects/qinghe-mall/docs/图片与字体.md)。
