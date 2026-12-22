package com.jq.course.servlet;

import com.jq.course.dao.AuthDAO;
import com.jq.course.model.LoginUser;
import com.jq.course.util.Roles;

import javax.servlet.ServletException;
import javax.servlet.http.HttpServlet;
import javax.servlet.http.HttpServletRequest;
import javax.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.sql.SQLException;
import java.util.Optional;

public class LoginServlet extends HttpServlet {
    private final AuthDAO authDAO = new AuthDAO();

    @Override
    protected void doGet(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        LoginUser current = Roles.current(request);
        if (current != null) {
            response.sendRedirect(request.getContextPath() + Roles.homePath(current.getRole()));
            return;
        }
        request.getRequestDispatcher("/login.jsp").forward(request, response);
    }

    @Override
    protected void doPost(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        String role = request.getParameter("role");
        String account = request.getParameter("account");
        String password = request.getParameter("password");
        request.setAttribute("selectedRole", role);
        request.setAttribute("account", account);

        try {
            Optional<LoginUser> user = authDAO.authenticate(role, account, password);
            if (user.isEmpty()) {
                request.setAttribute("loginError", "账号、密码或身份不匹配，请重新输入。");
                request.getRequestDispatcher("/login.jsp").forward(request, response);
                return;
            }
            request.getSession().invalidate();
            request.getSession(true).setAttribute(Roles.SESSION_KEY, user.get());
            response.sendRedirect(request.getContextPath() + Roles.homePath(role));
        } catch (SQLException e) {
            getServletContext().log("登录查询失败", e);
            request.setAttribute("loginError", "无法连接 SQL Server，请确认数据库已初始化和实例正在运行。");
            request.getRequestDispatcher("/login.jsp").forward(request, response);
        }
    }
}
