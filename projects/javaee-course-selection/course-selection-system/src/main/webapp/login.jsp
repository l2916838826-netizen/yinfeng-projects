<%@ page contentType="text/html;charset=UTF-8" language="java" %>
<%@ taglib prefix="c" uri="http://java.sun.com/jsp/jstl/core" %>
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>登录 - 学生选课系统</title>
    <link rel="stylesheet" href="${pageContext.request.contextPath}/assets/css/app.css">
</head>
<body class="login-body">
<main class="login-shell">
    <section class="login-story">
        <div class="brand-mark">
            <span class="brand-icon">JQ</span>
            <span>建桥教务</span>
        </div>
        <div class="story-copy">
            <span class="eyebrow light">COURSE SELECTION</span>
            <h1>让每一次选课<br>都清晰、简单。</h1>
            <p>JavaEE 学生选课网站系统，为管理员、教师和学生提供一致、安全的课程管理体验。</p>
        </div>
        <div class="story-metrics">
            <div><strong>3</strong><span>角色入口</span></div>
            <div><strong>SQL</strong><span>数据持久化</span></div>
            <div><strong>JSP</strong><span>动态页面</span></div>
        </div>
        <div class="story-orbit orbit-one"></div>
        <div class="story-orbit orbit-two"></div>
    </section>

    <section class="login-panel">
        <div class="login-form-wrap">
            <div class="mobile-brand">
                <span class="brand-icon">JQ</span>
                <span>建桥教务</span>
            </div>
            <span class="eyebrow">WELCOME BACK</span>
            <h2>登录选课系统</h2>
            <p class="muted">请选择身份并输入账号信息</p>

            <c:if test="${param.logout == '1'}">
                <div class="alert alert-success">你已安全退出系统。</div>
            </c:if>
            <c:if test="${not empty loginError}">
                <div class="alert alert-error">${loginError}</div>
            </c:if>

            <form action="${pageContext.request.contextPath}/login" method="post" class="login-form">
                <div class="role-switch" role="radiogroup" aria-label="登录身份">
                    <label class="role-option">
                        <input type="radio" name="role" value="STUDENT"
                               <c:if test="${empty selectedRole or selectedRole == 'STUDENT'}">checked</c:if>>
                        <span class="role-content"><b>学生</b><small>查看与选择课程</small></span>
                    </label>
                    <label class="role-option">
                        <input type="radio" name="role" value="TEACHER"
                               <c:if test="${selectedRole == 'TEACHER'}">checked</c:if>>
                        <span class="role-content"><b>教师</b><small>录入课程成绩</small></span>
                    </label>
                    <label class="role-option">
                        <input type="radio" name="role" value="ADMIN"
                               <c:if test="${selectedRole == 'ADMIN'}">checked</c:if>>
                        <span class="role-content"><b>管理员</b><small>维护课程信息</small></span>
                    </label>
                </div>

                <label class="field">
                    <span id="accountLabel">学生姓名</span>
                    <input id="account" name="account" type="text" autocomplete="username"
                           value="<c:out value='${account}'/>" placeholder="请输入演示学生甲" required>
                </label>
                <label class="field">
                    <span>密码</span>
                    <input id="password" name="password" type="password" autocomplete="current-password"
                           placeholder="请输入学号" required>
                </label>
                <button type="submit" class="btn btn-primary btn-block">进入系统</button>
            </form>

            <div class="demo-accounts">
                <div class="demo-title"><span>演示账号</span><i></i></div>
                <button type="button" class="demo-chip" data-demo-role="STUDENT" data-account="演示学生甲" data-password="DemoStudent#2026">
                    <b>学生</b><span>演示学生甲 / DemoStudent#2026</span>
                </button>
                <button type="button" class="demo-chip" data-demo-role="TEACHER" data-account="teacher01" data-password="DemoTeacher#2026">
                    <b>教师</b><span>teacher01 / DemoTeacher#2026</span>
                </button>
                <button type="button" class="demo-chip" data-demo-role="ADMIN" data-account="admin" data-password="DemoAdmin#2026">
                    <b>管理员</b><span>admin / DemoAdmin#2026</span>
                </button>
            </div>
        </div>
        <p class="login-footer">JavaEE 开发与实践课程大作业 · 2026</p>
    </section>
</main>
<script src="${pageContext.request.contextPath}/assets/js/app.js"></script>
</body>
</html>
