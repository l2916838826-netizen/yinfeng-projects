package com.jq.course.util;

import com.jq.course.model.LoginUser;

import javax.servlet.http.HttpServletRequest;
import javax.servlet.http.HttpSession;

public final class Roles {
    public static final String SESSION_KEY = "loginUser";

    private Roles() {
    }

    public static LoginUser current(HttpServletRequest request) {
        HttpSession session = request.getSession(false);
        if (session == null) {
            return null;
        }
        Object value = session.getAttribute(SESSION_KEY);
        return value instanceof LoginUser ? (LoginUser) value : null;
    }

    public static String homePath(String role) {
        if ("STUDENT".equals(role)) {
            return "/student/home";
        }
        if ("TEACHER".equals(role)) {
            return "/teacher/home";
        }
        return "/admin/home";
    }
}
