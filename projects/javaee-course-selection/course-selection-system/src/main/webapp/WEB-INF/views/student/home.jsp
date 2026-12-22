<%@ page contentType="text/html;charset=UTF-8" language="java" %>
<%@ taglib prefix="c" uri="http://java.sun.com/jsp/jstl/core" %>
<%@ taglib prefix="fmt" uri="http://java.sun.com/jsp/jstl/fmt" %>
<c:set var="viewTitle" value="我的课程" scope="request"/>
<c:set var="activeNav" value="home" scope="request"/>
<%@ include file="../includes/header.jspf" %>

<section class="welcome-card student-welcome">
    <div>
        <span class="eyebrow light">STUDENT PORTAL</span>
        <h2>欢迎你，<c:out value="${loginUser.displayName}"/>同学</h2>
        <p>你的选课记录与成绩会在这里集中呈现。合理安排本学期学习计划，保持稳定进度。</p>
    </div>
    <a class="btn btn-light" href="${ctx}/student/courses">进入选课 <span>→</span></a>
</section>

<section class="stats-grid">
    <article class="stat-card">
        <span class="stat-icon coral">课</span>
        <div><small>已选课程</small><strong>${fn:length(courses)}</strong><span>门课程</span></div>
    </article>
    <article class="stat-card">
        <span class="stat-icon teal">分</span>
        <div><small>总学分</small><strong><fmt:formatNumber value="${totalCredits}" minFractionDigits="1" maxFractionDigits="1"/></strong><span>学分</span></div>
    </article>
    <article class="stat-card">
        <span class="stat-icon blue">绩</span>
        <div><small>已出成绩</small><strong>${gradedCount}</strong><span>门课程</span></div>
    </article>
</section>

<section class="panel">
    <div class="panel-head">
        <div>
            <span class="eyebrow">MY SCHEDULE</span>
            <h3>已选课程列表</h3>
        </div>
        <span class="table-count">共 ${fn:length(courses)} 条记录</span>
    </div>
    <div class="table-wrap">
        <table>
            <thead>
            <tr>
                <th>课程号</th>
                <th>课程名称</th>
                <th>任课教师</th>
                <th>上课时间</th>
                <th>地点</th>
                <th>学分</th>
                <th>成绩</th>
                <th>操作</th>
            </tr>
            </thead>
            <tbody>
            <c:forEach var="course" items="${courses}">
                <tr>
                    <td><span class="code-tag"><c:out value="${course.courseId}"/></span></td>
                    <td><strong><c:out value="${course.courseName}"/></strong></td>
                    <td><c:out value="${course.teacherName}"/></td>
                    <td><c:out value="${course.classTime}"/></td>
                    <td><c:out value="${course.classroom}"/></td>
                    <td><fmt:formatNumber value="${course.credit}" minFractionDigits="1" maxFractionDigits="1"/></td>
                    <td>
                        <c:choose>
                            <c:when test="${not empty course.grade}">
                                <span class="grade-badge"><fmt:formatNumber value="${course.grade}" minFractionDigits="1" maxFractionDigits="2"/></span>
                            </c:when>
                            <c:otherwise><span class="status muted-status">未录入</span></c:otherwise>
                        </c:choose>
                    </td>
                    <td>
                        <form action="${ctx}/student/drop" method="post" class="inline-action-form"
                              data-confirm="确定退选“${fn:escapeXml(course.courseName)}”吗？">
                            <input type="hidden" name="courseId" value="<c:out value='${course.courseId}'/>">
                            <button type="submit" class="text-button danger-text">退课</button>
                        </form>
                    </td>
                </tr>
            </c:forEach>
            <c:if test="${empty courses}">
                <tr><td colspan="8" class="empty-cell">尚未选择课程，点击右上角“进入选课”开始。</td></tr>
            </c:if>
            </tbody>
        </table>
    </div>
</section>

<%@ include file="../includes/footer.jspf" %>
