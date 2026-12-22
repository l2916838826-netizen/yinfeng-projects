package com.jq.course.servlet;

import com.jq.course.dao.CourseDAO;
import com.jq.course.model.LoginUser;
import com.jq.course.model.OperationResult;
import com.jq.course.util.Flash;
import com.jq.course.util.Roles;

import javax.servlet.http.HttpServlet;
import javax.servlet.http.HttpServletRequest;
import javax.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.sql.SQLException;

public class DropCourseServlet extends HttpServlet {
    private final CourseDAO courseDAO = new CourseDAO();

    @Override
    protected void doPost(HttpServletRequest request, HttpServletResponse response) throws IOException {
        LoginUser user = Roles.current(request);
        String courseId = trim(request.getParameter("courseId"));
        if (courseId.isEmpty()) {
            Flash.error(request.getSession(), "课程号不能为空。");
            response.sendRedirect(request.getContextPath() + "/student/home");
            return;
        }

        try {
            OperationResult result = courseDAO.dropCourse(user.getUserId(), courseId);
            if (result.isSuccess()) {
                Flash.success(request.getSession(), result.getMessage());
            } else {
                Flash.error(request.getSession(), result.getMessage());
            }
        } catch (SQLException e) {
            getServletContext().log("退课失败", e);
            Flash.error(request.getSession(), "退课失败，请检查 SQL Server 连接。");
        }
        response.sendRedirect(request.getContextPath() + "/student/home");
    }

    private String trim(String value) {
        return value == null ? "" : value.trim();
    }
}
