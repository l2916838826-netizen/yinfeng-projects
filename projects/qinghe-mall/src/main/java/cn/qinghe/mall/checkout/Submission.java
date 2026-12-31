package cn.qinghe.mall.checkout;

import java.time.LocalDateTime;

/** 数据库中的下单指令。API 只返回 Receipt，RabbitMQ 消息只含 ticket 和投递序号。 */
public record Submission(String ticket, long userId, String requestId, String requestHash,
                         String addressHash, String payload, State state, String orderNo,
                         String reason, int attempts, LocalDateTime nextSendAt,
                         LocalDateTime createdAt, LocalDateTime deadline, LocalDateTime finishedAt) {
    public enum State { PENDING, SUCCEEDED, FAILED }

    public record Receipt(String requestId, State state, String orderNo, String reason,
                          LocalDateTime createdAt, LocalDateTime deadline) {}

    public Receipt receipt() {
        return new Receipt(requestId, state, orderNo, reason, createdAt, deadline);
    }
    public boolean pending() { return state == State.PENDING; }
    public record Dispatch(String ticket, int attempts) {}
}
