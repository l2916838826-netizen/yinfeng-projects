package com.jq.course.filter;

import com.jq.course.model.LoginUser;
import com.jq.course.util.Flash;
import com.jq.course.util.Roles;

import javax.servlet.Filter;
import javax.servlet.FilterChain;
import javax.servlet.FilterConfig;
import javax.servlet.ServletException;
import javax.servlet.ServletRequest;
import javax.servlet.ServletResponse;
import javax.servlet.http.HttpServletRequest;
import javax.servlet.http.HttpServletResponse;
import java.io.IOException;

public class AuthFilter implements Filter {
    @Override
    public void init(FilterConfig filterConfig) {
    }

    @Override
    public void doFilter(ServletRequest request, ServletResponse response, FilterChain chain)
            throws IOException, ServletException {
        HttpServletRequest httpRequest = (HttpServletRequest) request;
        HttpServletResponse httpResponse = (HttpServletResponse) response;
        String context = httpRequest.getContextPath();
        String path = httpRequest.getRequestURI().substring(context.length());

        if (isPublic(path)) {
            chain.doFilter(request, response);
            return;
        }

        LoginUser user = Roles.current(httpRequest);
        if (user == null) {
            httpResponse.sendRedirect(context + "/login");
            return;
        }

        boolean permitted =
                (path.startsWith("/student/") && user.isStudent())
                        || (path.startsWith("/teacher/") && user.isTeacher())
                        || (path.startsWith("/admin/") && user.isAdmin());
        if (!permitted) {
            Flash.error(httpRequest.getSession(), "当前账号没有访问该页面的权限。");
            httpResponse.sendRedirect(context + Roles.homePath(user.getRole()));
            return;
        }
        chain.doFilter(request, response);
    }

    private boolean isPublic(String path) {
        return path.equals("/")
                || path.equals("/index.jsp")
                || path.equals("/login")
                || path.equals("/logout")
                || path.startsWith("/assets/");
    }
}
