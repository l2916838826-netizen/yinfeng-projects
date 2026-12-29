package cn.qinghe.mall.config;

import cn.qinghe.mall.api.BusinessException;
import cn.qinghe.mall.model.Models.User;
import cn.qinghe.mall.service.Accounts;
import jakarta.servlet.http.*;
import java.util.*;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;
import org.springframework.web.servlet.HandlerInterceptor;
import org.springframework.web.servlet.HandlerMapping;

@Component
public class SessionGuard implements HandlerInterceptor {
    public static final String CUSTOMER="customerId", OPERATOR="operatorId", CURRENT="currentUser";
    private final Accounts accounts;

    public SessionGuard(Accounts accounts) { this.accounts=accounts; }

    public static String csrf(HttpSession session) {
        synchronized(session) {
            String value=(String)session.getAttribute("csrf");
            if (value==null) {
                value=UUID.randomUUID().toString();
                session.setAttribute("csrf",value);
            }
            return value;
        }
    }

    public static long uid(HttpServletRequest req) {
        return ((User)req.getAttribute(CURRENT)).id();
    }

    public static void requireManager(HttpServletRequest req) {
        if (!"ADMIN".equals(((User)req.getAttribute(CURRENT)).userRole()))
            throw new BusinessException(HttpStatus.FORBIDDEN,"仅店长可以管理账号或更改营业状态");
    }

    @Override
    public boolean preHandle(HttpServletRequest req, HttpServletResponse resp, Object handler) {
        resp.setHeader("Cache-Control","no-store");
        String route = Objects.toString(req.getAttribute(HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE), "");
        HttpSession session=req.getSession(false);
        if (!Set.of("GET","HEAD","OPTIONS").contains(req.getMethod())) {
            String token=req.getHeader("X-CSRF-Token");
            if (token==null || session==null || !token.equals(session.getAttribute("csrf"))) {
                throw new BusinessException(HttpStatus.FORBIDDEN,"会话已更新，请刷新页面重试");
            }
        }
        // 默认拒绝未知接口；顾客端和运营端各自拥有会话身份，可在两个标签中联合演示。
        if (route.startsWith("/api/public/") || route.startsWith("/api/auth/")) return true;
        boolean operator = route.startsWith("/api/admin/");
        if (!operator && !route.startsWith("/api/me/")) throw BusinessException.unauthorized();
        String attr = operator ? OPERATOR : CUSTOMER;
        User user=accounts.active(session==null ? null : (Long)session.getAttribute(attr));
        if (user == null || !(operator ? Set.of("ADMIN", "STAFF").contains(user.userRole())
                                     : "CUSTOMER".equals(user.userRole())))
            throw BusinessException.unauthorized();
        req.setAttribute(CURRENT,user);
        return true;
    }
}
