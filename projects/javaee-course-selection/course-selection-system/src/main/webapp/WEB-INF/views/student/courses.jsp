<%@ page contentType="text/html;charset=UTF-8" language="java" %>
<%@ taglib prefix="c" uri="http://java.sun.com/jsp/jstl/core" %>
<%@ taglib prefix="fmt" uri="http://java.sun.com/jsp/jstl/fmt" %>
<c:set var="viewTitle" value="在线选课" scope="request"/>
<c:set var="activeNav" value="courses" scope="request"/>
<%@ include file="../includes/header.jspf" %>

<section class="page-intro">
    <div>
        <span class="eyebrow">COURSE CATALOG</span>
        <h2>选择本学期课程</h2>
        <p>输入课程号和任课教师账号，或点击课程表中的“选择此课”自动填入。</p>
    </div>
    <a class="btn btn-ghost" href="${ctx}/student/home">返回我的课程</a>
</section>

<section class="selection-layout">
    <aside class="enroll-card">
        <span class="eyebrow light">QUICK ENROLL</span>
        <h3>快速选课</h3>
        <p>任课教师请填写教师账号，例如 <b>teacher01</b>。</p>
        <form action="${ctx}/student/enroll" method="post" class="stack-form">
            <label class="field dark-field">
                <span>课程号</span>
                <input id="courseIdInput" name="courseId" type="text" placeholder="例如 JSP101" required>
            </label>
            <label class="field dark-field">
                <span>任课教师账号</span>
                <input id="teacherInput" name="teacherAccount" type="text" placeholder="例如 teacher01" required>
            </label>
            <button class="btn btn-accent btn-block" type="submit">确认选修</button>
        </form>
        <div class="form-note"><span>i</span><p>选课成功后，成绩会自动初始化为“未录入”。同一门课程不能重复选择。</p></div>
    </aside>

    <section class="panel course-panel">
        <div class="panel-head">
            <div>
                <span class="eyebrow">OPEN COURSES</span>
                <h3>已开设课程</h3>
            </div>
            <span class="table-count">共 ${fn:length(availableCourses)} 门可选</span>
        </div>
        <div class="table-wrap">
            <table>
                <thead>
                <tr>
                    <th>课程号</th>
                    <th>课程名称</th>
                    <th>任课教师</th>
                    <th>时间 / 地点</th>
                    <th>学分</th>
                    <th>余量</th>
                    <th>操作</th>
                </tr>
                </thead>
                <tbody>
                <c:forEach var="course" items="${availableCourses}">
                    <tr>
                        <td><span class="code-tag"><c:out value="${course.courseId}"/></span></td>
                        <td><strong><c:out value="${course.courseName}"/></strong></td>
                        <td>
                            <c:out value="${course.teacherName}"/>
                            <small class="block-sub"><c:out value="${course.teacherAccount}"/></small>
                        </td>
                        <td>
                            <c:out value="${course.classTime}"/>
                            <small class="block-sub"><c:out value="${course.classroom}"/></small>
                        </td>
                        <td><fmt:formatNumber value="${course.credit}" minFractionDigits="1" maxFractionDigits="1"/></td>
                        <td>
                            <span class="${course.full ? 'status danger' : 'status success'}">${course.remaining} / ${course.capacity}</span>
                        </td>
                        <td>
                            <button type="button"
                                    class="btn btn-small btn-ghost"
                                    data-fill-course
                                    data-course-id="<c:out value='${course.courseId}'/>"
                                    data-teacher-account="<c:out value='${course.teacherAccount}'/>"
                                    <c:if test="${course.full}">disabled</c:if>>
                                ${course.full ? '人数已满' : '选择此课'}
                            </button>
                        </td>
                    </tr>
                </c:forEach>
                <c:if test="${empty availableCourses}">
                    <tr><td colspan="7" class="empty-cell">当前没有可选择的开放课程。</td></tr>
                </c:if>
                </tbody>
            </table>
        </div>
    </section>
</section>

<%@ include file="../includes/footer.jspf" %>
