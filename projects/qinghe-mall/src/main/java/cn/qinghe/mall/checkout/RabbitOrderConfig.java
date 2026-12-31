package cn.qinghe.mall.checkout;

import org.springframework.amqp.core.*;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
@ConditionalOnProperty(name = "mall.async-orders", havingValue = "true")
public class RabbitOrderConfig {
    @Bean
    FanoutExchange orderNotices(@Value("${mall.mq.queue}") String queue) {
        return new FanoutExchange(queue + ".notices");
    }

    @Bean
    AnonymousQueue noticeInbox() { return new AnonymousQueue(); }

    @Bean
    Binding noticeBinding(AnonymousQueue noticeInbox, FanoutExchange orderNotices) {
        return BindingBuilder.bind(noticeInbox).to(orderNotices);
    }

    @Bean
    Queue orderDeadLetters(@Value("${mall.mq.queue}") String queue) {
        return QueueBuilder.durable(queue + ".dead").build();
    }

    @Bean
    Queue orderCommands(@Value("${mall.mq.queue}") String queue) {
        return QueueBuilder.durable(queue)
            .deadLetterExchange("")
            .deadLetterRoutingKey(queue + ".dead")
            .build();
    }
}
