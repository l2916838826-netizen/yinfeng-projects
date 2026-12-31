package cn.qinghe.mall.checkout;

import cn.qinghe.mall.api.BusinessException;
import cn.qinghe.mall.mapper.*;
import cn.qinghe.mall.model.Models.*;
import cn.qinghe.mall.model.Requests.*;
import cn.qinghe.mall.service.*;
import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.time.LocalDateTime;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.*;
import org.mockito.ArgumentCaptor;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.redis.RedisConnectionFailureException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import static cn.qinghe.mall.checkout.OrderWorker.Outcome.*;
import static org.assertj.core.api.Assertions.*;
import static org.mockito.Mockito.*;

@SpringBootTest(properties = {
    "spring.datasource.url=jdbc:h2:mem:async;MODE=MySQL;DATABASE_TO_LOWER=TRUE;DB_CLOSE_DELAY=-1;LOCK_TIMEOUT=10000",
    "mall.async-orders=false"
})
@ActiveProfiles("test")
class AsyncCheckoutTest {
    @Autowired OrderSubmissions requests;
    @Autowired OrderWorker worker;
    @Autowired SubmissionMapper inbox;
    @Autowired MemberMapper users;
    @Autowired CatalogMapper products;
    @Autowired OrderService orders;
    @Autowired BasketService baskets;
    @Autowired JdbcTemplate jdbc;
    @Autowired Clock clock;
    @MockitoBean RedisStockLock locks;
    RedisStockLock.Lease lease;
    long uid, address;
    Checkout form;

    @BeforeEach
    void setUp() {
        lease = mock(RedisStockLock.Lease.class);
        when(locks.acquire(anyList())).thenReturn(lease);
        var key = new Key();
        users.insert(key, UUID.randomUUID().toString().substring(0, 20), "排队测试", "-", "CUSTOMER");
        uid = key.id;
        address = baskets.save(uid, null, new AddressForm("顾客甲", "13800000003", "上海市", "示例路 9 号", true)).id();
        form = new Checkout(UUID.randomUUID().toString(), address, List.of(new Line(7, 1)), "少用包装", 3590, false);
    }

    Submission claim() {
        var request = inbox.byRequest(uid, form.requestId());
        var now = LocalDateTime.now(clock).plusSeconds(10);
        assertThat(inbox.claim(request.ticket(), request.attempts(), now, now.plusSeconds(25))).isOne();
        assertThat(inbox.claim(request.ticket(), request.attempts(), now, now.plusSeconds(25))).isZero();
        return inbox.get(request.ticket());
    }

    @Test
    void idempotentSubmissionAndRedelivery() {
        int before = products.product(7).stock();
        var receipt = requests.enqueue(uid, form);
        assertThat(requests.enqueue(uid, form)).isEqualTo(receipt);
        assertThat(requests.pending(uid)).hasSize(1);
        assertThat(products.product(7).stock()).isEqualTo(before);
        assertThatThrownBy(() -> requests.progress(uid + 1, form.requestId())).isInstanceOf(BusinessException.class);
        var different = new Checkout(form.requestId(), address, form.items(), "另一笔订单", 3590, false);
        assertThatThrownBy(() -> requests.enqueue(uid, different)).hasMessageContaining("编号");
        var claimed = claim();
        assertThat(worker.process(claimed.ticket(), 1)).isEqualTo(SUCCEEDED);
        assertThat(worker.process(claimed.ticket(), 1)).isEqualTo(IGNORED);
        var done = requests.enqueue(uid, form);
        assertThat(done.state()).isEqualTo(Submission.State.SUCCEEDED);
        assertThat(done.orderNo()).isNotBlank();
        assertThat(inbox.get(claimed.ticket()).payload()).isNull();
        assertThat(requests.pending(uid)).isEmpty();
        assertThat(orders.page(uid, null, "", 1, 10).total()).isOne();
        assertThat(products.product(7).stock()).isEqualTo(before - 1);
        verify(lease).verifyAndExtend();
        verify(lease).close();
    }

    @Test
    void losingOwnershipRollsBackStockCartAndReceiptThenRetries() {
        baskets.change(uid, 7, 1);
        int before = products.product(7).stock();
        form = new Checkout(form.requestId(), address, form.items(), "", 3590, true);
        requests.enqueue(uid, form);
        doThrow(new IllegalStateException("租约过期")).doNothing().when(lease).verifyAndExtend();
        var claimed = claim();
        assertThat(worker.process(claimed.ticket(), 1)).isEqualTo(RETRY);
        assertThat(products.product(7).stock()).isEqualTo(before);
        assertThat(users.cart(uid)).containsExactly(new CartLine(7, 1));
        assertThat(orders.page(uid, null, "", 1, 8).total()).isZero();
        assertThat(inbox.get(claimed.ticket()).pending()).isTrue();
        var second = claim();
        assertThat(worker.process(second.ticket(), 1)).isEqualTo(IGNORED);
        assertThat(worker.process(second.ticket(), 2)).isEqualTo(SUCCEEDED);
        assertThat(users.cart(uid)).isEmpty();
        assertThat(products.product(7).stock()).isEqualTo(before - 1);
    }

    @Test
    void lockBusyAndDisconnectedNeverBypassRedis() {
        int before = products.product(7).stock();
        when(locks.acquire(anyList())).thenReturn(null)
            .thenThrow(new RedisConnectionFailureException("测试断连")).thenReturn(lease);
        requests.enqueue(uid, form);
        var first = claim();
        assertThat(worker.process(first.ticket(), 1)).isEqualTo(RETRY);
        assertThat(worker.process(claim().ticket(), 2)).isEqualTo(RETRY);
        assertThat(products.product(7).stock()).isEqualTo(before);
        assertThat(worker.process(claim().ticket(), 3)).isEqualTo(SUCCEEDED);
    }

    @Test
    void addressChangesAndAmountMismatchArePermanentRejections() {
        int before = products.product(7).stock();
        requests.enqueue(uid, form);
        var first = claim();
        baskets.save(uid, address, new AddressForm("顾客甲", "13800000004", "上海市", "示例路 10 号", true));
        assertThat(worker.process(first.ticket(), 1)).isEqualTo(FAILED);
        assertThat(inbox.get(first.ticket()).reason()).contains("地址");
        form = new Checkout(UUID.randomUUID().toString(), address, form.items(), "", 1, false);
        requests.enqueue(uid, form);
        var second = claim();
        assertThat(worker.process(second.ticket(), 1)).isEqualTo(FAILED);
        assertThat(worker.process(second.ticket(), 1)).isEqualTo(IGNORED);
        assertThat(inbox.get(second.ticket()).reason()).contains("金额");
        assertThat(products.product(7).stock()).isEqualTo(before);
    }

    @Test
    void publisherFailureAndStaleDeliveryAreRecoverable() {
        requests.enqueue(uid, form);
        var rabbit = mock(RabbitTemplate.class);
        var relay = new RabbitOrderRelay(inbox, rabbit, worker, clock, "test.checkout");
        String ticket = inbox.byRequest(uid, form.requestId()).ticket();
        ArgumentCaptor<Message> msg = ArgumentCaptor.forClass(Message.class);
        ArgumentCaptor<CorrelationData> corr = ArgumentCaptor.forClass(CorrelationData.class);
        relay.dispatch();
        verify(rabbit).send(eq(""), eq("test.checkout"), msg.capture(), corr.capture());
        assertThat(msg.getValue().getMessageProperties().getDeliveryMode()).isEqualTo(MessageDeliveryMode.PERSISTENT);
        assertThat(new String(msg.getValue().getBody(), StandardCharsets.US_ASCII)).isEqualTo(ticket + "/1");
        corr.getValue().getFuture().complete(new CorrelationData.Confirm(false, "测试拒绝"));
        assertThat(inbox.get(ticket).nextSendAt()).isBefore(LocalDateTime.now(clock).plusSeconds(3));
        var second = claim();
        relay.receive(msg.getValue());
        assertThat(requests.pending(uid)).hasSize(1);
        relay.receive(new Message((second.ticket() + "/2").getBytes(StandardCharsets.US_ASCII)));
        assertThat(inbox.get(ticket).state()).isEqualTo(Submission.State.SUCCEEDED);
        assertThatThrownBy(() -> relay.receive(new Message(new byte[120])))
            .isInstanceOf(AmqpRejectAndDontRequeueException.class);
    }

    @Test
    void expiredRequestCannotCreateAnOrder() {
        int before = products.product(7).stock();
        requests.enqueue(uid, form);
        var current = claim();
        var now = LocalDateTime.now(clock);
        jdbc.update("update order_submission set deadline=? where ticket=?", now.minusSeconds(1), current.ticket());
        new RabbitOrderRelay(inbox, mock(RabbitTemplate.class), worker, clock, "test.checkout").expire();
        assertThat(worker.process(current.ticket(), 1)).isEqualTo(IGNORED);
        assertThat(requests.progress(uid, form.requestId()).reason()).contains("超时");
        assertThat(products.product(7).stock()).isEqualTo(before);
        assertThat(inbox.get(current.ticket()).payload()).isNull();
    }

    @Test
    void competingSweepersOnlyExpirePendingAndOverdueRecords() throws Exception {
        requests.enqueue(uid, form);
        var row = claim();
        var now = LocalDateTime.now(clock);
        assertThat(inbox.expire(row.ticket(), now)).isZero();
        assertThat(inbox.overdue(now)).doesNotContain(row.ticket());
        jdbc.update("update order_submission set deadline=? where ticket=?", now.minusSeconds(2), row.ticket());
        assertThat(inbox.overdue(now)).contains(row.ticket());
        var pool = java.util.concurrent.Executors.newFixedThreadPool(2);
        var gate = new java.util.concurrent.CyclicBarrier(2);
        java.util.concurrent.Callable<Integer> expire = () -> {
            gate.await(5, java.util.concurrent.TimeUnit.SECONDS);
            return inbox.expire(row.ticket(), now);
        };
        try {
            var first = pool.submit(expire);
            var second = pool.submit(expire);
            assertThat(first.get() + second.get()).isOne();
        } finally {
            pool.shutdownNow();
        }
        assertThat(inbox.overdue(now)).doesNotContain(row.ticket());
        assertThat(worker.process(row.ticket(), 1)).isEqualTo(IGNORED);
        verifyNoInteractions(locks);
    }
}
