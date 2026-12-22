# JavaEE 学生选课系统

基于 JSP、Servlet、JDBC 和 SQL Server 的三端选课系统，可用 Maven 打包为 WAR 并部署到 Tomcat 9。

## 功能

- 学生端：查看本人已选课程、学分与成绩，按课程号和任课教师账号选课或退课。
- 教师端：查看本人所教课程的选课学生，录入或修改 0～100 分成绩。
- 管理员端：新增、修改、删除课程，并维护教师、学分、容量、时间和开放状态。
- 访问控制：三端使用独立会话入口并进行 URL 角色隔离；数据库查询使用预编译语句。

## 演示账号

以下凭据由公开的 `database/init.sql` 创建，只用于本地功能演示，不是任何真实账号：

| 身份 | 登录名 | 密码 |
| --- | --- | --- |
| 学生 | `演示学生甲` | `DemoStudent#2026` |
| 教师 | `teacher01` | `DemoTeacher#2026` |
| 管理员 | `admin` | `DemoAdmin#2026` |

脚本还包含两名演示学生、五门处于不同开放状态的课程，以及已出成绩和未出成绩的选课记录。所有记录均为明确虚构的演示数据。

## 本地运行

需要 JDK 17、Maven 3.9+、SQL Server 和 Tomcat 9。公开仓库不包含本机数据库、Tomcat 分发包、构建产物或自动化截图。

### 1. 初始化数据库

以下命令使用当前 Windows 身份连接本机 `SQLEXPRESS`。脚本会重建 `CourseSelectionDB` 中的五张业务表，不会修改或启用 `sa` 账号。

```powershell
sqlcmd -S ".\SQLEXPRESS" -E -C -b -f 65001 -i ".\database\init.sql"
```

在 SQL Server 配置管理器中启用 TCP 1433 并重启实例，然后确认端口可访问：

```powershell
Test-NetConnection 127.0.0.1 -Port 1433
```

### 2. 配置数据库连接

仓库中的 `src/main/resources/db.properties` 不保存用户名或密码。请为运行应用的进程设置自己的数据库登录信息：

```powershell
$env:COURSE_DB_USER = "<your_sql_login>"
$env:COURSE_DB_PASSWORD = "<your_sql_password>"
```

如需连接其他实例或数据库，可额外设置 `COURSE_DB_URL`；默认地址为 `jdbc:sqlserver://localhost:1433;databaseName=CourseSelectionDB;encrypt=false;trustServerCertificate=true;loginTimeout=10`。建议只在本地开发环境中使用专门的低权限登录，不要复用管理员账号。

### 3. 构建并部署

```powershell
Set-Location .\course-selection-system
mvn clean package
```

将生成的 `target/course-selection.war` 部署到 Tomcat 9。默认上下文路径为 `/course-selection`，页面地址为：

```text
http://127.0.0.1:8080/course-selection/
```

## 在 Eclipse 中导入

1. 启动 Eclipse IDE for Enterprise Java and Web Developers。
2. 选择 `File -> Import -> General -> Existing Projects into Workspace`。
3. 选择本目录下的 `course-selection-system`。
4. 在 `Window -> Preferences -> Server -> Runtime Environments` 中添加本机安装的 Tomcat 9。
5. 确认项目 Facets 使用 `Dynamic Web Module 4.0` 与 Java 17，再将项目部署到 Tomcat。

## 项目结构

```text
javaee-course-selection
├─ database/init.sql                     SQL Server 建库、建表和虚构演示数据
└─ course-selection-system               Eclipse Dynamic Web Project / Maven WAR
   ├─ src/main/java/com/jq/course
   │  ├─ dao                             JDBC 数据访问与选课事务
   │  ├─ filter                          编码、提示消息、角色权限过滤器
   │  ├─ model                           用户、课程、成绩等模型
   │  ├─ servlet                         登录与三端业务 Servlet
   │  └─ util                            数据库连接、会话与提示工具
   ├─ src/main/resources/db.properties   不含任何账号或密码
   └─ src/main/webapp
      ├─ assets                          CSS 与前端交互脚本
      ├─ WEB-INF/views                   三端 JSP 页面
      ├─ WEB-INF/lib                     SQL Server JDBC 11.2.0
      └─ WEB-INF/web.xml
```

## 数据库表

- `student(student_id, name, password, major, class_name)`
- `teacher(teacher_id, account, name, password)`
- `administrator(account, name, password)`
- `course(course_id, course_name, credit, teacher_id, capacity, classroom, class_time, is_open)`
- `sc(student_id, course_id, grade, selected_at)`

`sc` 使用 `(student_id, course_id)` 联合主键防止重复选课，外键保证学生、教师和课程引用完整。

## 环境变量

| 变量 | 用途 |
| --- | --- |
| `COURSE_DB_URL` | 可选，覆盖默认 JDBC 地址 |
| `COURSE_DB_USER` | 必填，数据库登录名 |
| `COURSE_DB_PASSWORD` | 必填，数据库登录密码 |

## 安全说明

这是教学演示项目。演示用户的密码以明文写入初始化数据，便于展示课程要求和登录流程；请勿将这套认证方式直接用于生产环境。真实数据库凭据只应保存在部署环境或密钥管理服务中，不要写回仓库。
