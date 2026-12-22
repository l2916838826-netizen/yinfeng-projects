-- 公开演示库初始化脚本（仅含明确虚构的演示数据）。
-- 此脚本不会修改或启用 SQL Server 的 sa 账号。
-- 请使用具备建库和建表权限的本地账号运行；账号和密码只通过部署环境配置。
USE master;
GO

IF DB_ID(N'CourseSelectionDB') IS NULL
BEGIN
    CREATE DATABASE CourseSelectionDB;
END;
GO

USE CourseSelectionDB;
GO

IF OBJECT_ID(N'dbo.sc', N'U') IS NOT NULL DROP TABLE dbo.sc;
IF OBJECT_ID(N'dbo.course', N'U') IS NOT NULL DROP TABLE dbo.course;
IF OBJECT_ID(N'dbo.student', N'U') IS NOT NULL DROP TABLE dbo.student;
IF OBJECT_ID(N'dbo.teacher', N'U') IS NOT NULL DROP TABLE dbo.teacher;
IF OBJECT_ID(N'dbo.administrator', N'U') IS NOT NULL DROP TABLE dbo.administrator;
GO

CREATE TABLE dbo.student (
    student_id      VARCHAR(20)   NOT NULL PRIMARY KEY,
    name            NVARCHAR(50)  NOT NULL,
    password        VARCHAR(30)   NOT NULL,
    major           NVARCHAR(80)  NULL,
    class_name      NVARCHAR(50)  NULL
);

CREATE TABLE dbo.teacher (
    teacher_id      VARCHAR(20)   NOT NULL PRIMARY KEY,
    account         VARCHAR(30)   NOT NULL UNIQUE,
    name            NVARCHAR(50)  NOT NULL,
    password        VARCHAR(30)   NOT NULL
);

CREATE TABLE dbo.administrator (
    account         VARCHAR(30)   NOT NULL PRIMARY KEY,
    name            NVARCHAR(50)  NOT NULL,
    password        VARCHAR(30)   NOT NULL
);

CREATE TABLE dbo.course (
    course_id       VARCHAR(20)   NOT NULL PRIMARY KEY,
    course_name     NVARCHAR(100) NOT NULL,
    credit          DECIMAL(3,1)  NOT NULL CHECK (credit > 0),
    teacher_id      VARCHAR(20)   NOT NULL,
    capacity        INT           NOT NULL CHECK (capacity > 0),
    classroom       NVARCHAR(50)  NULL,
    class_time      NVARCHAR(50)  NULL,
    is_open         BIT           NOT NULL DEFAULT 1,
    CONSTRAINT fk_course_teacher FOREIGN KEY (teacher_id)
        REFERENCES dbo.teacher(teacher_id)
);

CREATE TABLE dbo.sc (
    student_id      VARCHAR(20)   NOT NULL,
    course_id       VARCHAR(20)   NOT NULL,
    grade           DECIMAL(5,2)  NULL CHECK (grade IS NULL OR (grade >= 0 AND grade <= 100)),
    selected_at     DATETIME2(0)  NOT NULL DEFAULT GETDATE(),
    CONSTRAINT pk_sc PRIMARY KEY (student_id, course_id),
    CONSTRAINT fk_sc_student FOREIGN KEY (student_id)
        REFERENCES dbo.student(student_id),
    CONSTRAINT fk_sc_course FOREIGN KEY (course_id)
        REFERENCES dbo.course(course_id)
);
GO

-- 以下账号和密码只用于本地功能演示，不是任何真实系统的凭据。
INSERT INTO dbo.administrator(account, name, password)
VALUES ('admin', N'演示管理员', 'DemoAdmin#2026');

INSERT INTO dbo.teacher(teacher_id, account, name, password)
VALUES
    ('T001', 'teacher01', N'演示教师甲', 'DemoTeacher#2026'),
    ('T002', 'teacher02', N'演示教师乙', 'DemoTeacher#2026');

INSERT INTO dbo.student(student_id, name, password, major, class_name)
VALUES
    ('DEMO2026001', N'演示学生甲', 'DemoStudent#2026', N'计算机类（演示）', N'计算机类B24-1'),
    ('DEMO2026002', N'演示学生乙', 'DemoStudent#2026', N'计算机类（演示）', N'计算机类B24-1'),
    ('DEMO2026003', N'演示学生丙', 'DemoStudent#2026', N'计算机类（演示）', N'计算机类B24-2');

INSERT INTO dbo.course(course_id, course_name, credit, teacher_id, capacity, classroom, class_time, is_open)
VALUES
    ('JSP101', N'JSP Web应用开发', 3.0, 'T001', 40, N'实训楼305', N'周一 1-2节', 1),
    ('JAVA201', N'Java EE企业级开发', 3.0, 'T001', 35, N'实训楼306', N'周二 3-4节', 1),
    ('DB201', N'数据库原理及应用', 3.0, 'T002', 50, N'教学楼A201', N'周三 5-6节', 1),
    ('WEB202', N'Web前端开发', 2.5, 'T002', 45, N'机房B302', N'周四 1-2节', 1),
    ('SE301', N'软件工程', 2.0, 'T001', 30, N'教学楼A305', N'周五 3-4节', 0);

INSERT INTO dbo.sc(student_id, course_id, grade)
VALUES
    ('DEMO2026001', 'JSP101', 88.50),
    ('DEMO2026001', 'DB201', NULL),
    ('DEMO2026002', 'JSP101', NULL),
    ('DEMO2026002', 'JAVA201', 76.00),
    ('DEMO2026003', 'JSP101', 92.00),
    ('DEMO2026003', 'DB201', 85.50);
GO
