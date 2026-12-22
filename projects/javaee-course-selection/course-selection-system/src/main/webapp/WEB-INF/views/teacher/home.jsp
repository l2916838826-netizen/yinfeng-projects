<%@ page contentType="text/html;charset=UTF-8" language="java" %>
<%@ taglib prefix="c" uri="http://java.sun.com/jsp/jstl/core" %>
<%@ taglib prefix="fmt" uri="http://java.sun.com/jsp/jstl/fmt" %>
<c:set var="viewTitle" value="成绩管理" scope="request"/>
<c:set var="activeNav" value="grades" scope="request"/>
<%@ include file="../includes/header.jspf" %>

<section class="welcome-card teacher-welcome">
    <div>
        <span class="eyebrow light">TEACHER WORKSPACE</span>
        <h2>欢迎你，<c:out value="${loginUser.displayName}"/>老师</h2>
        <p>请录入选修您课程的学生成绩。成绩保存后会立即同步到学生端。</p>
    </div>
    <div class="welcome-number"><strong>${fn:length(gradeRows)}</strong><span>条选课记录</span></div>
</section>

<section class="mini-course-grid">
    <c:forEach var="course" items="${teacherCourses}">
        <article class="mini-course-card">
            <div class="mini-course-top">
                <span class="code-tag"><c:out value="${course.courseId}"/></span>
                <span class="status ${course.open ? 'success' : 'muted-status'}">${course.open ? '开放' : '关闭'}</span>
            </div>
            <h3><c:out value="${course.courseName}"/></h3>
            <p><c:out value="${course.classTime}"/> · <c:out value="${course.classroom}"/></p>
            <div class="progress-line">
                <span style="width:${course.capacity > 0 ? course.selectedCount * 100 / course.capacity : 0}%"></span>
            </div>
            <small>${course.selectedCount} / ${course.capacity} 人已选</small>
        </article>
    </c:forEach>
    <c:if test="${empty teacherCourses}">
        <article class="mini-course-card empty-card">暂无分配给你的课程。</article>
    </c:if>
</section>

<section class="panel">
    <div class="panel-head">
        <div>
            <span class="eyebrow">GRADE BOOK</span>
            <h3>学生成绩录入</h3>
        </div>
        <span class="table-count">成绩范围 0–100</span>
    </div>
    <div class="table-wrap">
        <table>
            <thead>
            <tr>
                <th>课程号</th>
                <th>课程名称</th>
                <th>学生学号</th>
                <th>学生姓名</th>
                <th>当前成绩</th>
                <th>录入 / 修改成绩</th>
            </tr>
            </thead>
            <tbody>
            <c:forEach var="row" items="${gradeRows}">
                <tr>
                    <td><span class="code-tag"><c:out value="${row.courseId}"/></span></td>
                    <td><strong><c:out value="${row.courseName}"/></strong></td>
                    <td><c:out value="${row.studentId}"/></td>
                    <td><c:out value="${row.studentName}"/></td>
                    <td>
                        <c:choose>
                            <c:when test="${not empty row.grade}">
                                <span class="grade-badge"><fmt:formatNumber value="${row.grade}" minFractionDigits="1" maxFractionDigits="2"/></span>
                            </c:when>
                            <c:otherwise><span class="status muted-status">未录入</span></c:otherwise>
                        </c:choose>
                    </td>
                    <td>
                        <form action="${ctx}/teacher/grade" method="post" class="inline-grade-form">
                            <input type="hidden" name="courseId" value="<c:out value='${row.courseId}'/>">
                            <input type="hidden" name="studentId" value="<c:out value='${row.studentId}'/>">
                            <input name="grade" type="number" min="0" max="100" step="0.5"
                                   value="<c:out value='${row.grade}'/>" placeholder="0-100" required>
                            <button class="btn btn-small btn-primary" type="submit">保存</button>
                        </form>
                    </td>
                </tr>
            </c:forEach>
            <c:if test="${empty gradeRows}">
                <tr><td colspan="6" class="empty-cell">暂时没有学生选择你的课程。</td></tr>
            </c:if>
            </tbody>
        </table>
    </div>
</section>

<%@ include file="../includes/footer.jspf" %>
