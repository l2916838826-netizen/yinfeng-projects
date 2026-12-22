package com.jq.course.servlet;

import com.jq.course.dao.CourseDAO;
import com.jq.course.model.OperationResult;
import com.jq.course.util.Flash;

import javax.servlet.http.HttpServlet;
import javax.servlet.http.HttpServletRequest;
import javax.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.sql.SQLException;

public class CourseDeleteServlet extends HttpServlet {
    private final CourseDAO courseDAO = new CourseDAO();

    @Override
    protected void doPost(HttpServletRequest request, HttpServletResponse response) throws IOException {
        String courseId = request.getParameter("courseId");
        try {
            OperationResult result = courseDAO.deleteCourse(courseId == null ? "" : courseId.trim());
            if (result.isSuccess()) {
                Flash.success(request.getSession(), result.getMessage());
            } else {
                Flash.error(request.getSession(), result.getMessage());
            }
        } catch (SQLException e) {
            getServletContext().log("课程删除失败", e);
            Flash.error(request.getSession(), "课程删除失败，请稍后重试。");
        }
        response.sendRedirect(request.getContextPath() + "/admin/home");
    }
}
