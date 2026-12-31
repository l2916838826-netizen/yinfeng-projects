package cn.qinghe.mall.checkout;

import cn.qinghe.mall.config.OrderSocket;
import cn.qinghe.mall.model.Models.Notice;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.regex.Pattern;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.core.*;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionalEventListener;

/**
 * 每个实例都有独立的临时通知队列。顾客付款的实例直接推送本机 WebSocket，
 * 其他实例仅接收事件类型和单号。提醒允许丢失，订单列表始终从数据库读取。
 */
@Component
@ConditionalOnProperty(name = "mall.async-orders", havingValue = "true")
public class OrderNoticeRelay {
    private static final Logger LOG = LoggerFactory.getLogger(OrderNoticeRelay.class);
    private static final Pattern EVENT = Pattern.compile("(PAID|CANCELLED|COMPLETED|REMIND)/(QH[0-9]{12}[0-9A-F]{8})");
    private final String node = UUID.randomUUID().toString();
    private final OrderSocket socket;
    private final RabbitTemplate rabbit;
    private final FanoutExchange exchange;

    public OrderNoticeRelay(OrderSocket socket, RabbitTemplate rabbit, FanoutExchange exchange) {
        this.socket = socket;
        this.rabbit = rabbit;
        this.exchange = exchange;
    }

    @TransactionalEventListener
    public void broadcast(Notice event) {
        String wire = event.kind() + "/" + event.orderNo();
        Message message = MessageBuilder.withBody(wire.getBytes(StandardCharsets.US_ASCII))
            .setAppId(node).setContentType("text/plain")
            .setDeliveryMode(MessageDeliveryMode.NON_PERSISTENT).build();
        try {
            rabbit.send(exchange.getName(), "", message);
        } catch (RuntimeException unavailable) {
            LOG.warn("跨实例商家提醒暂不可用，请刷新后台查看订单，异常类型 {}", unavailable.getClass().getSimpleName());
        }
    }

    @RabbitListener(queues = "#{noticeInbox.name}")
    public void relay(Message message) {
        if (node.equals(message.getMessageProperties().getAppId()) || message.getBody().length > 40) return;
        var match = EVENT.matcher(new String(message.getBody(), StandardCharsets.US_ASCII));
        if (match.matches()) socket.push(new Notice(match.group(1), match.group(2)));
    }
}
