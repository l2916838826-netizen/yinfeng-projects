package com.jq.course.util;

import javax.servlet.http.HttpServletRequest;
import javax.servlet.http.HttpSession;

public final class Flash {
    private Flash() {
    }

    public static void success(HttpSession session, String message) {
        put(session, "success", message);
    }

    public static void error(HttpSession session, String message) {
        put(session, "error", message);
    }

    private static void put(HttpSession session, String type, String message) {
        session.setAttribute("flashMessage", message);
        session.setAttribute("flashType", type);
    }

    public static void expose(HttpServletRequest request) {
        HttpSession session = request.getSession(false);
        if (session == null) {
            return;
        }
        Object message = session.getAttribute("flashMessage");
        if (message != null) {
            request.setAttribute("flashMessage", message);
            request.setAttribute("flashType", session.getAttribute("flashType"));
            session.removeAttribute("flashMessage");
            session.removeAttribute("flashType");
        }
    }
}
