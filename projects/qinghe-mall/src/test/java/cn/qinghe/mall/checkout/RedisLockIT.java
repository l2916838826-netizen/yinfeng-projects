package cn.qinghe.mall.checkout;

import cn.qinghe.mall.model.Requests.Line;
import java.time.Duration;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.*;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.data.redis.connection.RedisStandaloneConfiguration;
import org.springframework.data.redis.connection.lettuce.LettuceConnectionFactory;
import org.springframework.data.redis.core.StringRedisTemplate;
import static org.assertj.core.api.Assertions.*;

/** 显式运行 mvn -Dtest=RedisLockIT test，只用本地独立 Redis 及随机命名空间。 */
@EnabledIfEnvironmentVariable(named = "QH_TEST_REDIS_PORT", matches = "[0-9]+")
class RedisLockIT {
    private final String ns = "qhtest-" + UUID.randomUUID();
    private final Line apple = new Line(1, 1), pear = new Line(2, 1);
    private LettuceConnectionFactory connection;
    private StringRedisTemplate redis;
    private RedisStockLock lock;

    @BeforeEach
    void connect() {
        var config = new RedisStandaloneConfiguration("127.0.0.1",
            Integer.parseInt(System.getenv("QH_TEST_REDIS_PORT")));
        String password = System.getenv("QH_TEST_REDIS_PASSWORD");
        if (password != null && !password.isBlank()) config.setPassword(password);
        connection = new LettuceConnectionFactory(config);
        connection.afterPropertiesSet();
        redis = new StringRedisTemplate(connection);
        lock = new RedisStockLock(redis, ns);
    }

    @AfterEach
    void close() {
        connection.destroy();
    }

    @Test
    void allOrNothingAndOwnerOnlyUnlock() {
        var old = lock.acquire(List.of(pear, apple));
        assertThat(old).isNotNull();
        String key = "qinghe:{" + ns + "}:stock:1";
        assertThat(redis.getExpire(key)).isBetween(1L, 30L);
        assertThat(lock.acquire(List.of(apple))).isNull();
        // 用较短 TTL 模拟原持有者暂停到租期结束。
        redis.expire(key, Duration.ZERO);
        try (var replacement = lock.acquire(List.of(apple))) {
            assertThat(replacement).isNotNull();
            assertThatThrownBy(old::verifyAndExtend).isInstanceOf(IllegalStateException.class);
            old.close();
            assertThat(lock.acquire(List.of(apple))).isNull();
            replacement.verifyAndExtend();
            assertThat(lock.acquire(List.of(pear, apple))).isNull();
            try (var onlyPear = lock.acquire(List.of(pear))) {
                assertThat(onlyPear).isNotNull();
            }
        }
        assertThat(redis.hasKey(key)).isFalse();
    }

    @Test
    void twelveThreadsHaveOnlyOneOwner() throws Exception {
        var pool = Executors.newFixedThreadPool(12);
        var ready = new CountDownLatch(12);
        var gate = new CountDownLatch(1);
        var checked = new CountDownLatch(12);
        var owners = new AtomicInteger();
        var finished = new java.util.ArrayList<Future<Void>>();
        try {
            for (int i = 0; i < 12; i++) {
                finished.add(pool.submit(() -> {
                    ready.countDown();
                    gate.await();
                    try (var lease = lock.acquire(List.of(apple))) {
                        if (lease != null) owners.incrementAndGet();
                        checked.countDown();
                        assertThat(checked.await(8, TimeUnit.SECONDS)).isTrue();
                    }
                    return null;
                }));
            }
            assertThat(ready.await(8, TimeUnit.SECONDS)).isTrue();
            gate.countDown();
            for (var task : finished) task.get(12, TimeUnit.SECONDS);
            assertThat(owners.get()).isOne();
        } finally {
            pool.shutdownNow();
        }
    }
}
