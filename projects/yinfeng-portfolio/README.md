# YINFENG · 刘胤峰的开发作品集

[在线访问作品集](https://l2916838826-netizen.github.io/yinfeng-projects/) · [浏览项目档案](https://l2916838826-netizen.github.io/yinfeng-projects/#projects)

这个静态网站收录了 [项目合集](../../README.md) 中的 8 个项目。每个项目都有独立的三维模型、运行截图、实现说明和 GitHub 源码入口。

![云端观测站与作品集首页](assets/site-home.png)

## 本地预览

直接打开 [index.html](index.html) 即可使用。也可以在本目录启动静态服务器。

```powershell
python -m http.server 8080 --bind 127.0.0.1
```

打开 [首页](http://127.0.0.1:8080/) 或直接查看 [选课系统的运行截图](http://127.0.0.1:8080/#projects/campus/screens/1)。网站无需安装前端依赖。缺少 WebGL 时，浏览器会显示静态模型图。

## 浏览作品

- 首页有云端观测站、跨海大桥和数据中心三个场景。拖拽旋转，滚轮或双指缩放。按 `N` 切换昼夜，按 `P` 打开项目档案。
- 选择项目缩略图，查看模型的点云、线稿和分解视图。点击「运行截图」查看实际界面，点击图片放大。
- 左右方向键切换当前场景、项目或截图。浏览截图时，按住 `Shift` 再按左右方向键可切换项目。大图中用 `+`、`-`、`0` 控制缩放，按 `Esc` 关闭。
- 技术栈中的每个方向都链接到相关项目。在线简历列出教育经历、技术方向与代表项目。

![明理项目模型与部件标注](assets/site-inspect.png)

## 项目索引

网址片段可以直接加在页面地址末尾。例如 `#projects/gym/screens/2` 会显示预约管理截图。通过 HTTP 或 HTTPS 浏览时，「复制链接」会保留项目和截图位置。双击本地文件打开时，按钮会复制对应的 GitHub 源码地址。

| 项目源码 | 网址片段 | 展示模型 |
| --- | --- | --- |
| [伴我童行](../care-companion/) | `#projects/care` | 兔耳摄像头 |
| [明理](../math-assistant/) | `#projects/math` | 计算器 |
| [跨境电商物流管理系统](../cbelms/) | `#projects/cargo` | 集装箱船 |
| [图形与颜色识别](../shape-recognizer/) | `#projects/vision` | 相机 |
| [力练](../lilian/) | `#projects/lift` | 哑铃 |
| [JavaEE 学生选课系统](../javaee-course-selection/) | `#projects/campus` | 教材与学位帽 |
| [健身房会员管理系统](../gym-management/) | `#projects/gym` | 壶铃 |
| [个人作品集](./) | `#projects/site` | 笔记本电脑 |

## 维护与隐私

项目内容、源码目录、截图清单和技能关联都在 [projects.js](projects.js)。[app.js](app.js) 负责导航、图片浏览与交互，[model.js](model.js) 负责建模和渲染。[style.css](style.css) 与 [effects.css](effects.css) 控制布局和动效。Three.js 随站点分发，许可见 [THREE-LICENSE.txt](assets/THREE-LICENSE.txt)。

公开版不包含简历 PDF、内嵌简历文件、邮箱或电话。校园和物流项目沿用脱敏截图。健身房截图来自独立初始化的演示数据库，图中的会员与教练均为虚构人物。
