package cn.qinghe.mall.checkout;

import cn.qinghe.mall.mapper.SubmissionMapper;
import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.time.LocalDateTime;
import java.util.concurrent.TimeUnit;
import java.util.regex.Pattern;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageBuilder;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

/**
 * 持久化发件箱。发布确认只表示代理收到消息，订单状态以消费者提交的数据库事务为准。
 * 消费者或发布进程中断时，领取租期到期会重新生成一轮投递。
 */
@Component
@ConditionalOnProperty(name = "mall.async-orders", havingValue = "true")
public class RabbitOrderRelay {
    private static final Logger LOG = LoggerFactory.getLogger(RabbitOrderRelay.class);
    private static final Pattern COMMAND = Pattern.compile("([0-9a-f]{32})/([1-9][0-9]{0,8})");
    private final SubmissionMapper db;
    private final RabbitTemplate rabbit;
    private final OrderWorker worker;
    private final Clock clock;
    private final String queue;

    public RabbitOrderRelay(SubmissionMapper db, RabbitTemplate rabbit, OrderWorker worker, Clock clock,
                            @Value("${mall.mq.queue}") String queue) {
        this.db = db;
        this.rabbit = rabbit;
        this.worker = worker;
        this.clock = clock;
        this.queue = queue;
    }

    @Scheduled(fixedDelayString = "${mall.mq.poll-ms}", initialDelay = 750)
    public void dispatch() {
        for (var due : db.due(LocalDateTime.now(clock))) {
            var now = LocalDateTime.now(clock);
            if (db.claim(due.ticket(), due.attempts(), now, now.plusSeconds(25)) != 1) continue;
            int attempt = due.attempts() + 1;
            if (!send(due.ticket(), attempt)) break;
        }
    }

    private boolean send(String ticket, int attempt) {
        String wire = ticket + "/" + attempt;
        Message message = MessageBuilder.withBody(wire.getBytes(StandardCharsets.US_ASCII))
            .setContentType("text/plain").setMessageId(wire)
            .setDeliveryMode(MessageDeliveryMode.PERSISTENT).build();
        var correlation = new CorrelationData(wire);
        try {
            // 使用默认交换机按队列名路由。mandatory 返回和代理拒绝均提前安排重试。
            rabbit.send("", queue, message, correlation);
            correlation.getFuture().orTimeout(6, TimeUnit.SECONDS).whenComplete((confirm, error) -> {
                if (error != null || !confirm.isAck() || correlation.getReturned() != null) {
                    defer(ticket, attempt);
                }
            });
            return true;
        } catch (RuntimeException unavailable) {
            defer(ticket, attempt);
            return false;
        }
    }

    private void defer(String ticket, int attempt) {
        LOG.warn("订单消息 {} 第 {} 轮未确认，稍后重试", ticket, attempt);
        db.retry(ticket, attempt, LocalDateTime.now(clock).plusSeconds(Math.min(10, attempt)));
    }

    @Scheduled(fixedDelay = 1000, initialDelay = 1000)
    public void expire() {
        var now = LocalDateTime.now(clock);
        for (String ticket : db.overdue(now)) db.expire(ticket, now);
    }

    @RabbitListener(queues = "${mall.mq.queue}", concurrency = "${mall.mq.concurrency}",
                    autoStartup = "${mall.mq.consumers}")
    public void receive(Message message) {
        byte[] body = message.getBody();
        if (body.length > 42) throw new AmqpRejectAndDontRequeueException("无效的下单指令");
        var match = COMMAND.matcher(new String(body, StandardCharsets.US_ASCII));
        if (!match.matches()) throw new AmqpRejectAndDontRequeueException("无效的下单指令");
        // AUTO 在同步方法正常返回后确认。数据库完全不可用时抛出异常进入死信队列，
        // 原发件箱记录仍保留，数据库恢复后可继续投递。
        var result = worker.process(match.group(1), Integer.parseInt(match.group(2)));
        LOG.debug("订单消息 {} 处理结果 {}", match.group(1), result);
    }
}
