package cn.qinghe.mall.checkout;

import cn.qinghe.mall.api.BusinessException;
import cn.qinghe.mall.checkout.Submission.Receipt;
import cn.qinghe.mall.mapper.MemberMapper;
import cn.qinghe.mall.mapper.SubmissionMapper;
import cn.qinghe.mall.model.Models.Address;
import cn.qinghe.mall.model.Requests.Checkout;
import cn.qinghe.mall.model.Requests.Line;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Clock;
import java.time.LocalDateTime;
import java.util.HexFormat;
import java.util.List;
import java.util.UUID;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import static cn.qinghe.mall.api.BusinessException.*;

@Service
public class OrderSubmissions {
    private final SubmissionMapper db;
    private final MemberMapper users;
    private final ObjectMapper json;
    private final Clock clock;
    private final boolean enabled;
    private final int deadlineSeconds;

    public OrderSubmissions(SubmissionMapper db, MemberMapper users, ObjectMapper json, Clock clock,
                             @Value("${mall.async-orders}") boolean enabled,
                             @Value("${mall.mq.deadline-seconds}") int deadlineSeconds) {
        this.db = db;
        this.users = users;
        this.json = json;
        this.clock = clock;
        this.enabled = enabled;
        this.deadlineSeconds = deadlineSeconds;
        if (deadlineSeconds < 5 || deadlineSeconds > 3600) {
            throw new IllegalArgumentException("排队时限必须在 5 到 3600 秒之间");
        }
    }

    public boolean enabled() { return enabled; }

    @Transactional
    public Receipt enqueue(long uid, Checkout form) {
        // 相同顾客的并发重试按用户行串行化。事务只持久化请求，不等待中间件。
        users.lock(uid);
        String payload = encode(form);
        String fingerprint = digest(payload);
        Submission previous = db.byRequest(uid, form.requestId());
        if (previous != null) {
            if (!previous.requestHash().equals(fingerprint)) {
                throw conflict("请求编号已用于另一笔订单，请重新确认");
            }
            return previous.receipt();
        }
        if (form.items().stream().map(Line::productId).distinct().count() != form.items().size()) {
            throw bad("商品不可重复提交");
        }
        Address address = users.address(uid, form.addressId());
        if (address == null) throw bad("请选择自己的收货地址");
        var now = LocalDateTime.now(clock).truncatedTo(java.time.temporal.ChronoUnit.MILLIS);
        var row = new Submission(UUID.randomUUID().toString().replace("-", ""), uid,
            form.requestId(), fingerprint, deliveryHash(address), payload,
            Submission.State.PENDING, null, null, 0, now, now, now.plusSeconds(deadlineSeconds), null);
        db.insert(row);
        return row.receipt();
    }

    public Receipt progress(long uid, String requestId) {
        var record = db.byRequest(uid, requestId);
        if (record == null) throw missing("未找到这笔下单请求");
        return record.receipt();
    }

    public List<Receipt> pending(long uid) {
        return db.pending(uid).stream().map(Submission::receipt).toList();
    }

    Checkout read(Submission request) {
        try {
            return json.readValue(request.payload(), Checkout.class);
        } catch (JsonProcessingException e) {
            throw new IllegalStateException("下单请求无法读取", e);
        }
    }

    void recheckOwnerAndAddress(Submission request, Checkout form) {
        users.lock(request.userId());
        var owner = users.byId(request.userId());
        if (owner == null || !owner.enabled() || !"CUSTOMER".equals(owner.userRole())) {
            throw BusinessException.unauthorized();
        }
        var current = users.address(request.userId(), form.addressId());
        if (current == null || !request.addressHash().equals(deliveryHash(current))) {
            throw conflict("收货地址已变化，请重新确认");
        }
    }

    private String deliveryHash(Address a) {
        return digest(encode(List.of(a.recipient(), a.phone(), a.area(), a.detail())));
    }

    private String encode(Object value) {
        try {
            return json.writeValueAsString(value);
        } catch (JsonProcessingException e) {
            throw new IllegalStateException("下单信息无法存储", e);
        }
    }

    private static String digest(String value) {
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256")
                .digest(value.getBytes(StandardCharsets.UTF_8)));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }
}
