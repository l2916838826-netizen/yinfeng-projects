package com.jq.course.servlet;

import com.jq.course.dao.CourseDAO;
import com.jq.course.model.LoginUser;
import com.jq.course.util.Roles;

import javax.servlet.ServletException;
import javax.servlet.http.HttpServlet;
import javax.servlet.http.HttpServletRequest;
import javax.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.sql.SQLException;

public class TeacherHomeServlet extends HttpServlet {
    private final CourseDAO courseDAO = new CourseDAO();

    @Override
    protected void doGet(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        LoginUser user = Roles.current(request);
        try {
            request.setAttribute("teacherCourses", courseDAO.listTeacherCourses(user.getUserId()));
            request.setAttribute("gradeRows", courseDAO.listTeacherGrades(user.getUserId()));
        } catch (SQLException e) {
            getServletContext().log("教师页面查询失败", e);
            request.setAttribute("loadError", "教师课程数据加载失败，请检查 SQL Server 连接。");
        }
        request.getRequestDispatcher("/WEB-INF/views/teacher/home.jsp").forward(request, response);
    }
}
