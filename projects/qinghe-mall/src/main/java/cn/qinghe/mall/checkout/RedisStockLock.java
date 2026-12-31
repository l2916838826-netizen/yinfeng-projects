package cn.qinghe.mall.checkout;

import cn.qinghe.mall.model.Requests.Line;
import java.util.List;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;
import org.springframework.stereotype.Component;

/**
 * 一笔订单涉及的商品一次性加锁，任一商品已占用则全部不加。
 * 同一商城的键使用相同的 Redis hash tag，便于在一个槽中执行 Lua。
 */
@Component
public class RedisStockLock {
    private static final Logger LOG = LoggerFactory.getLogger(RedisStockLock.class);
    private static final String LEASE_MILLIS = "30000";

    private static final DefaultRedisScript<Long> ACQUIRE = new DefaultRedisScript<>("""
        for _, key in ipairs(KEYS) do
            if redis.call('exists', key) == 1 then return 0 end
        end
        for _, key in ipairs(KEYS) do
            redis.call('set', key, ARGV[1], 'NX', 'PX', ARGV[2])
        end
        return 1
        """, Long.class);
    private static final DefaultRedisScript<Long> EXTEND = new DefaultRedisScript<>("""
        for _, key in ipairs(KEYS) do
            if redis.call('get', key) ~= ARGV[1] then return 0 end
        end
        for _, key in ipairs(KEYS) do redis.call('pexpire', key, ARGV[2]) end
        return 1
        """, Long.class);
    private static final DefaultRedisScript<Long> RELEASE = new DefaultRedisScript<>("""
        local count = 0
        for _, key in ipairs(KEYS) do
            if redis.call('get', key) == ARGV[1] then
                count = count + redis.call('del', key)
            end
        end
        return count
        """, Long.class);

    private final StringRedisTemplate redis;
    private final String prefix;

    public RedisStockLock(StringRedisTemplate redis, @Value("${mall.mq.queue}") String queue) {
        if (!queue.matches("[a-zA-Z0-9_.-]{1,100}")) throw new IllegalArgumentException("请检查订单队列名称");
        this.redis = redis;
        this.prefix = "qinghe:{" + queue + "}:stock:";
    }

    public Lease acquire(List<Line> items) {
        List<String> keys = items.stream().map(Line::productId).distinct().sorted()
            .map(id -> prefix + id).toList();
        if (keys.isEmpty()) throw new IllegalArgumentException("商品不能为空");
        String owner = UUID.randomUUID().toString();
        Long ok = redis.execute(ACQUIRE, keys, owner, LEASE_MILLIS);
        return Long.valueOf(1).equals(ok) ? new Lease(keys, owner) : null;
    }

    public final class Lease implements AutoCloseable {
        private final List<String> keys;
        private final String owner;

        private Lease(List<String> keys, String owner) {
            this.keys = keys;
            this.owner = owner;
        }

        /** 在数据库提交前检查所有商品的持有者。锁失效时整个订单事务回滚。 */
        public void verifyAndExtend() {
            if (!Long.valueOf(1).equals(redis.execute(EXTEND, keys, owner, LEASE_MILLIS))) {
                throw new IllegalStateException("商品锁已过期或持有者已改变");
            }
        }

        @Override
        public void close() {
            try {
                redis.execute(RELEASE, keys, owner);
            } catch (RuntimeException failure) {
                // 提交结果不能因释放失败而反转。进程退出或断网时由有限租期清理锁。
                LOG.warn("释放库存锁失败，将由 Redis 租期清理，异常类型 {}", failure.getClass().getSimpleName());
            }
        }
    }
}
