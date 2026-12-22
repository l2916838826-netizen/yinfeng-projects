package com.jq.course.servlet;

import com.jq.course.dao.CourseDAO;
import com.jq.course.model.LoginUser;
import com.jq.course.model.StudentCourse;
import com.jq.course.util.Roles;

import javax.servlet.ServletException;
import javax.servlet.http.HttpServlet;
import javax.servlet.http.HttpServletRequest;
import javax.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.math.BigDecimal;
import java.sql.SQLException;
import java.util.List;

public class StudentHomeServlet extends HttpServlet {
    private final CourseDAO courseDAO = new CourseDAO();

    @Override
    protected void doGet(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        LoginUser user = Roles.current(request);
        try {
            List<StudentCourse> courses = courseDAO.listStudentCourses(user.getUserId());
            BigDecimal totalCredits = courses.stream()
                    .map(StudentCourse::getCredit)
                    .reduce(BigDecimal.ZERO, BigDecimal::add);
            long gradedCount = courses.stream().filter(course -> course.getGrade() != null).count();
            request.setAttribute("courses", courses);
            request.setAttribute("totalCredits", totalCredits);
            request.setAttribute("gradedCount", gradedCount);
            request.getRequestDispatcher("/WEB-INF/views/student/home.jsp").forward(request, response);
        } catch (SQLException e) {
            getServletContext().log("学生首页查询失败", e);
            request.setAttribute("loadError", "课程数据加载失败，请检查 SQL Server 连接。");
            request.getRequestDispatcher("/WEB-INF/views/student/home.jsp").forward(request, response);
        }
    }
}
