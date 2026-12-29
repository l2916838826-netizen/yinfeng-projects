package cn.qinghe.mall.service;

import cn.qinghe.mall.mapper.OrderMapper;
import java.time.Clock;
import java.time.LocalDateTime;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class ExpirationJob {
    private final OrderMapper orders;
    private final OrderService service;
    private final Clock clock;

    public ExpirationJob(OrderMapper orders,OrderService service,Clock clock) {
        this.orders=orders;
        this.service=service;
        this.clock=clock;
    }

    @Scheduled(fixedDelay=30000,initialDelay=2000)
    public void run() {
        for(String orderNo:orders.expired(LocalDateTime.now(clock))) service.expire(orderNo);
    }
}
