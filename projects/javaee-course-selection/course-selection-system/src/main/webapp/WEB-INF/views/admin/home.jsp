<%@ page contentType="text/html;charset=UTF-8" language="java" %>
<%@ taglib prefix="c" uri="http://java.sun.com/jsp/jstl/core" %>
<%@ taglib prefix="fmt" uri="http://java.sun.com/jsp/jstl/fmt" %>
<c:set var="viewTitle" value="课程维护" scope="request"/>
<c:set var="activeNav" value="admin" scope="request"/>
<%@ include file="../includes/header.jspf" %>

<section class="welcome-card admin-welcome">
    <div>
        <span class="eyebrow light">ADMIN CONSOLE</span>
        <h2>欢迎你，系统管理员</h2>
        <p>在这里录入课程、调整任课教师和容量，并管理课程开放状态。</p>
    </div>
    <div class="welcome-number"><strong>${fn:length(courses)}</strong><span>门课程</span></div>
</section>

<section class="admin-layout">
    <section class="panel admin-table-panel">
        <div class="panel-head">
            <div>
                <span class="eyebrow">COURSE DATABASE</span>
                <h3>学校课程表</h3>
            </div>
            <span class="table-count">实时读取 SQL Server</span>
        </div>
        <div class="table-wrap">
            <table>
                <thead>
                <tr>
                    <th>课程</th>
                    <th>任课教师</th>
                    <th>学分</th>
                    <th>人数</th>
                    <th>状态</th>
                    <th>操作</th>
                </tr>
                </thead>
                <tbody>
                <c:forEach var="course" items="${courses}">
                    <tr>
                        <td>
                            <span class="code-tag"><c:out value="${course.courseId}"/></span>
                            <strong class="block-main"><c:out value="${course.courseName}"/></strong>
                        </td>
                        <td>
                            <c:out value="${course.teacherName}"/>
                            <small class="block-sub"><c:out value="${course.teacherId}"/> · <c:out value="${course.teacherAccount}"/></small>
                        </td>
                        <td><fmt:formatNumber value="${course.credit}" minFractionDigits="1" maxFractionDigits="1"/></td>
                        <td>${course.selectedCount} / ${course.capacity}</td>
                        <td><span class="status ${course.open ? 'success' : 'muted-status'}">${course.open ? '开放' : '关闭'}</span></td>
                        <td>
                            <div class="action-row">
                                <button type="button" class="text-button"
                                        data-edit-course
                                        data-course-id="<c:out value='${course.courseId}'/>"
                                        data-course-name="<c:out value='${course.courseName}'/>"
                                        data-credit="<c:out value='${course.credit}'/>"
                                        data-teacher-id="<c:out value='${course.teacherId}'/>"
                                        data-capacity="${course.capacity}"
                                        data-classroom="<c:out value='${course.classroom}'/>"
                                        data-class-time="<c:out value='${course.classTime}'/>"
                                        data-open="${course.open}">编辑</button>
                            <form action="${ctx}/admin/course/delete" method="post" data-confirm="确定删除课程“${fn:escapeXml(course.courseName)}”吗？该课程的选课记录也会一并删除。">
                                    <input type="hidden" name="courseId" value="<c:out value='${course.courseId}'/>">
                                    <button type="submit" class="text-button danger-text">删除</button>
                                </form>
                            </div>
                        </td>
                    </tr>
                </c:forEach>
                <c:if test="${empty courses}">
                    <tr><td colspan="6" class="empty-cell">暂无课程，请使用右侧表单新建课程。</td></tr>
                </c:if>
                </tbody>
            </table>
        </div>
    </section>

    <aside class="panel editor-panel">
        <div class="panel-head compact-head">
            <div>
                <span class="eyebrow">COURSE EDITOR</span>
                <h3 id="editorTitle">新建课程</h3>
            </div>
            <button type="button" class="text-button" id="resetEditor">清空</button>
        </div>
        <form action="${ctx}/admin/course/save" method="post" class="stack-form" id="courseEditor">
            <label class="field">
                <span>课程号</span>
                <input name="courseId" id="courseId" type="text" maxlength="20" placeholder="例如 JSP101" required>
            </label>
            <label class="field">
                <span>课程名称</span>
                <input name="courseName" id="courseName" type="text" maxlength="100" placeholder="请输入课程名称" required>
            </label>
            <div class="field-row">
                <label class="field">
                    <span>学分</span>
                    <input name="credit" id="credit" type="number" min="0.1" max="20" step="0.5" placeholder="3.0" required>
                </label>
                <label class="field">
                    <span>容量</span>
                    <input name="capacity" id="capacity" type="number" min="1" max="500" placeholder="40" required>
                </label>
            </div>
            <label class="field">
                <span>任课教师</span>
                <select name="teacherId" id="teacherId" required>
                    <option value="">请选择教师</option>
                    <c:forEach var="teacher" items="${teacherOptions}">
                        <option value="<c:out value='${teacher.teacherId}'/>">
                            <c:out value="${teacher.name}"/>（<c:out value="${teacher.account}"/>）
                        </option>
                    </c:forEach>
                </select>
            </label>
            <label class="field">
                <span>上课时间</span>
                <input name="classTime" id="classTime" type="text" maxlength="50" placeholder="例如 周一 1-2节">
            </label>
            <label class="field">
                <span>上课地点</span>
                <input name="classroom" id="classroom" type="text" maxlength="50" placeholder="例如 实训楼305">
            </label>
            <label class="check-field">
                <input type="checkbox" name="open" id="open" value="true" checked>
                <span><b>开放选课</b><small>关闭后学生无法选择该课程</small></span>
            </label>
            <button type="submit" class="btn btn-primary btn-block">保存课程信息</button>
        </form>
    </aside>
</section>

<%@ include file="../includes/footer.jspf" %>
