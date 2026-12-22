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
import java.math.BigDecimal;
import java.sql.SQLException;

public class GradeUpdateServlet extends HttpServlet {
    private final CourseDAO courseDAO = new CourseDAO();

    @Override
    protected void doPost(HttpServletRequest request, HttpServletResponse response) throws IOException {
        LoginUser user = Roles.current(request);
        String studentId = trim(request.getParameter("studentId"));
        String courseId = trim(request.getParameter("courseId"));
        try {
            BigDecimal grade = new BigDecimal(trim(request.getParameter("grade")));
            if (grade.compareTo(BigDecimal.ZERO) < 0 || grade.compareTo(new BigDecimal("100")) > 0) {
                throw new IllegalArgumentException("成绩必须在0至100之间。");
            }
            OperationResult result = courseDAO.updateGrade(
                    user.getUserId(), studentId, courseId, grade
            );
            if (result.isSuccess()) {
                Flash.success(request.getSession(), result.getMessage());
            } else {
                Flash.error(request.getSession(), result.getMessage());
            }
        } catch (NumberFormatException e) {
            Flash.error(request.getSession(), "请输入有效数字成绩。");
        } catch (IllegalArgumentException e) {
            Flash.error(request.getSession(), e.getMessage());
        } catch (SQLException e) {
            getServletContext().log("成绩保存失败", e);
            Flash.error(request.getSession(), "成绩保存失败，请检查 SQL Server 连接。");
        }
        response.sendRedirect(request.getContextPath() + "/teacher/home");
    }

    private String trim(String value) {
        return value == null ? "" : value.trim();
    }
}
