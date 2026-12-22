package com.jq.course.servlet;

import com.jq.course.dao.CourseDAO;
import com.jq.course.model.OperationResult;
import com.jq.course.util.Flash;

import javax.servlet.http.HttpServlet;
import javax.servlet.http.HttpServletRequest;
import javax.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.math.BigDecimal;
import java.sql.SQLException;

public class CourseSaveServlet extends HttpServlet {
    private final CourseDAO courseDAO = new CourseDAO();

    @Override
    protected void doPost(HttpServletRequest request, HttpServletResponse response) throws IOException {
        String courseId = trim(request.getParameter("courseId"));
        String courseName = trim(request.getParameter("courseName"));
        String teacherId = trim(request.getParameter("teacherId"));
        String classroom = trim(request.getParameter("classroom"));
        String classTime = trim(request.getParameter("classTime"));
        boolean open = "true".equals(request.getParameter("open"));

        try {
            BigDecimal credit = new BigDecimal(trim(request.getParameter("credit")));
            int capacity = Integer.parseInt(trim(request.getParameter("capacity")));
            if (!courseId.matches("[A-Za-z0-9_-]{2,20}")) {
                throw new IllegalArgumentException("课程号须为2至20位字母、数字、下划线或短横线。");
            }
            if (courseName.isEmpty() || courseName.length() > 100) {
                throw new IllegalArgumentException("课程名称不能为空且不能超过100个字符。");
            }
            if (credit.compareTo(BigDecimal.ZERO) <= 0 || credit.compareTo(new BigDecimal("20")) > 0) {
                throw new IllegalArgumentException("学分须大于0且不超过20。");
            }
            if (capacity < 1 || capacity > 500) {
                throw new IllegalArgumentException("课程容量须在1至500之间。");
            }
            if (teacherId.isEmpty()) {
                throw new IllegalArgumentException("请选择任课教师。");
            }

            OperationResult result = courseDAO.saveCourse(
                    courseId, courseName, credit, teacherId, capacity, classroom, classTime, open
            );
            if (result.isSuccess()) {
                Flash.success(request.getSession(), result.getMessage());
            } else {
                Flash.error(request.getSession(), result.getMessage());
            }
        } catch (NumberFormatException e) {
            Flash.error(request.getSession(), "学分或课程容量格式不正确。");
        } catch (IllegalArgumentException e) {
            Flash.error(request.getSession(), e.getMessage());
        } catch (SQLException e) {
            getServletContext().log("课程保存失败", e);
            Flash.error(request.getSession(), "课程保存失败，请检查 SQL Server 连接。");
        }
        response.sendRedirect(request.getContextPath() + "/admin/home");
    }

    private String trim(String value) {
        return value == null ? "" : value.trim();
    }
}
