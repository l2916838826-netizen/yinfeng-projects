package cn.qinghe.mall.checkout;

import cn.qinghe.mall.api.BusinessException;
import cn.qinghe.mall.mapper.SubmissionMapper;
import cn.qinghe.mall.service.OrderService;
import java.time.Clock;
import java.time.LocalDateTime;
import java.util.concurrent.ThreadLocalRandom;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@Service
public class OrderWorker {
    private static final Logger LOG = LoggerFactory.getLogger(OrderWorker.class);
    private final SubmissionMapper db;
    private final OrderSubmissions submissions;
    private final OrderService orders;
    private final RedisStockLock locks;
    private final TransactionTemplate transaction;
    private final Clock clock;

    public OrderWorker(SubmissionMapper db, OrderSubmissions submissions, OrderService orders,
                       RedisStockLock locks, PlatformTransactionManager manager, Clock clock) {
        this.db = db;
        this.submissions = submissions;
        this.orders = orders;
        this.locks = locks;
        this.clock = clock;
        transaction = new TransactionTemplate(manager);
        transaction.setTimeout(12);
    }

    public enum Outcome { SUCCEEDED, FAILED, RETRY, IGNORED }

    /** 由监听器同步调用。正常返回代表数据库已完成处理，或已持久化下一次重试时间。 */
    public Outcome process(String ticket, int attempt) {
        Submission snapshot = db.get(ticket);
        if (stale(snapshot, attempt)) return Outcome.IGNORED;
        if (expired(snapshot)) return refuse(ticket, attempt, "排队已超时，请重新下单");
        try {
            var form = submissions.read(snapshot);
            // 加锁在事务外，释放在提交或回滚之后。锁忙时不占用数据库连接等待。
            try (var lease = locks.acquire(form.items())) {
                if (lease == null) return retry(ticket, attempt, ThreadLocalRandom.current().nextInt(90, 360));
                return transaction.execute(status -> {
                    var row = db.lock(ticket);
                    if (stale(row, attempt)) return Outcome.IGNORED;
                    if (expired(row)) throw BusinessException.conflict("排队已超时，请重新下单");
                    submissions.recheckOwnerAndAddress(row, form);
                    var result = orders.create(row.userId(), form);
                    var finished = LocalDateTime.now(clock);
                    if (!finished.isBefore(row.deadline())) throw BusinessException.conflict("排队已超时，请重新下单");
                    if (db.succeed(ticket, result.order().orderNo(), finished) != 1) {
                        throw new IllegalStateException("回执写入失败");
                    }
                    lease.verifyAndExtend();
                    return Outcome.SUCCEEDED;
                });
            }
        } catch (BusinessException rejected) {
            // 业务拒绝是终态。订单事务已回滚，单独保存失败原因。
            return refuse(ticket, attempt, rejected.getMessage());
        } catch (RuntimeException failure) {
            LOG.warn("异步订单 {} 第 {} 次执行未完成，准备重试，异常类型 {}",
                    ticket, attempt, failure.getClass().getSimpleName());
            return retry(ticket, attempt, Math.min(5000, 300 * Math.min(attempt, 20)));
        }
    }

    private boolean expired(Submission row) {
        return !LocalDateTime.now(clock).isBefore(row.deadline());
    }

    private boolean stale(Submission row, int attempt) {
        return row == null || !row.pending() || attempt < 1 || row.attempts() != attempt;
    }

    private Outcome refuse(String ticket, int attempt, String reason) {
        return db.fail(ticket, attempt, reason, LocalDateTime.now(clock)) == 1 ? Outcome.FAILED : Outcome.IGNORED;
    }

    private Outcome retry(String ticket, int attempt, int delayMillis) {
        var retryAt = LocalDateTime.now(clock).plusNanos(delayMillis * 1_000_000L);
        return db.retry(ticket, attempt, retryAt) == 1 ? Outcome.RETRY : Outcome.IGNORED;
    }
}
