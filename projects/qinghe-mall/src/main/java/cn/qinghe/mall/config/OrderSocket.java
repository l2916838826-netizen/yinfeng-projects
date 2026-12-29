package cn.qinghe.mall.config;

import cn.qinghe.mall.model.Models.Notice;
import cn.qinghe.mall.service.Accounts;
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.servlet.http.HttpSession;
import java.util.*;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.*;
import org.springframework.http.server.*;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.transaction.event.TransactionalEventListener;
import org.springframework.web.socket.*;
import org.springframework.web.socket.config.annotation.*;
import org.springframework.web.socket.handler.TextWebSocketHandler;
import org.springframework.web.socket.server.HandshakeInterceptor;

/** 只向已登录的在职运营人员推送单号。事务提交后才发送，不经网络传递收件人资料。 */
@Configuration
@EnableWebSocket
public class OrderSocket extends TextWebSocketHandler implements WebSocketConfigurer, HandshakeInterceptor {
    private final Map<String, WebSocketSession> clients=new ConcurrentHashMap<>();
    private final ObjectMapper json;
    private final Accounts accounts;

    public OrderSocket(ObjectMapper json, Accounts accounts) {
        this.json=json;
        this.accounts=accounts;
    }

    @Override
    public void registerWebSocketHandlers(WebSocketHandlerRegistry registry) {
        registry.addHandler(this,"/api/admin/live").addInterceptors(this);
    }

    private boolean authorized(HttpSession session) {
        if (session==null) return false;
        var person=accounts.active((Long)session.getAttribute(SessionGuard.OPERATOR));
        return person!=null && Set.of("ADMIN","STAFF").contains(person.userRole());
    }

    @Override
    public boolean beforeHandshake(ServerHttpRequest req, ServerHttpResponse res,
                                   WebSocketHandler handler, Map<String,Object> attrs) {
        if (req instanceof ServletServerHttpRequest servlet) {
            var session=servlet.getServletRequest().getSession(false);
            if (authorized(session)) {
                attrs.put("session",session);
                return true;
            }
        }
        res.setStatusCode(HttpStatus.UNAUTHORIZED);
        return false;
    }

    @Override public void afterHandshake(ServerHttpRequest req, ServerHttpResponse res,
                                         WebSocketHandler handler, Exception ex) {}
    @Override public void afterConnectionEstablished(WebSocketSession socket) {
        clients.put(socket.getId(),socket);
    }
    @Override public void afterConnectionClosed(WebSocketSession socket, CloseStatus status) {
        clients.remove(socket.getId());
    }

    @Scheduled(fixedDelay=25000)
    public void heartbeat() { push(new Notice("PING","")); }

    @TransactionalEventListener
    public void push(Notice notice) {
        for (var client:clients.values()) {
            try {
                if (!client.isOpen() || !authorized((HttpSession)client.getAttributes().get("session"))) {
                    drop(client);
                    continue;
                }
                synchronized(client) { client.sendMessage(new TextMessage(json.writeValueAsString(notice))); }
            } catch (Exception ex) { drop(client); }
        }
    }

    private void drop(WebSocketSession client) {
        clients.remove(client.getId());
        try { client.close(); } catch (Exception ignored) {}
    }
}
