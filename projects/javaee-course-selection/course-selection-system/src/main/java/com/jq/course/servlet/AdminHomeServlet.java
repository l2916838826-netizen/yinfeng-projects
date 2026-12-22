package com.jq.course.servlet;

import com.jq.course.dao.CourseDAO;

import javax.servlet.ServletException;
import javax.servlet.http.HttpServlet;
import javax.servlet.http.HttpServletRequest;
import javax.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.sql.SQLException;

public class AdminHomeServlet extends HttpServlet {
    private final CourseDAO courseDAO = new CourseDAO();

    @Override
    protected void doGet(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        try {
            request.setAttribute("courses", courseDAO.listAllCourses());
            request.setAttribute("teacherOptions", courseDAO.listTeacherOptions());
        } catch (SQLException e) {
            getServletContext().log("管理员课程查询失败", e);
            request.setAttribute("loadError", "课程数据加载失败，请检查 SQL Server 连接。");
        }
        request.getRequestDispatcher("/WEB-INF/views/admin/home.jsp").forward(request, response);
    }
}
