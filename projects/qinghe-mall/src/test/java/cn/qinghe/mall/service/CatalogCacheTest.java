package cn.qinghe.mall.service;

import cn.qinghe.mall.mapper.CatalogMapper;
import cn.qinghe.mall.model.Models.*;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Duration;
import java.time.LocalDateTime;
import java.util.List;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.data.redis.RedisConnectionFailureException;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.ValueOperations;
import org.springframework.test.util.ReflectionTestUtils;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.*;

/** 只替换 Redis 和数据库的读写边界，保留真实的目录筛选、JSON 和缓存逻辑。 */
class CatalogCacheTest {
    private final CatalogMapper db = mock(CatalogMapper.class);
    private final StringRedisTemplate redis = mock(StringRedisTemplate.class);
    @SuppressWarnings("unchecked")
    private final ValueOperations<String, String> values = mock(ValueOperations.class);
    private final CatalogService service = new CatalogService(
        db, redis, new ObjectMapper().findAndRegisterModules(), mock(ImageStore.class)
    );
    private final Product orange = new Product(7, 1, "脐橙", "当季", "箱", "赣州",
        "/images/p7.webp", 2990, 3990, 8, "", true, true, 0,
        LocalDateTime.of(2026, 3, 1, 15, 0), "水果", true, 0);

    @BeforeEach
    void setUp() {
        service.cacheEnabled = true;
        service.shippingFee = 600;
        service.freeShipping = 5900;
        ReflectionTestUtils.setField(service, "paymentMinutes", 15);
        when(redis.opsForValue()).thenReturn(values);
        when(db.shop()).thenReturn(new Shop(true, 10));
        when(db.categories()).thenReturn(List.of(
            new Category(1, "水果", "/images/c1.webp", 10, true),
            new Category(2, "已停用", "/images/c2.webp", 20, false)));
        when(db.products()).thenReturn(List.of(orange));
    }

    @Test
    void onlyPublicCatalogIsCachedAndVersionChangesInvalidateIt() {
        String key = "qinghe:catalog:v1:10";
        Catalog fresh = service.list(false);
        assertThat(fresh.categories()).hasSize(1);
        var captured = ArgumentCaptor.forClass(String.class);
        verify(values).set(eq(key), captured.capture(), eq(Duration.ofMinutes(3)));
        when(values.get(key)).thenReturn(captured.getValue());
        assertThat(service.list(false)).isEqualTo(fresh);
        verify(db, times(1)).products();

        assertThat(service.list(true).categories()).hasSize(2);
        verify(db, times(2)).products();
        verify(values, times(2)).get(key);

        when(db.shop()).thenReturn(new Shop(false, 11));
        when(db.products()).thenReturn(List.of());
        var changed = service.list(false);
        assertThat(changed.open()).isFalse();
        assertThat(changed.products()).isEmpty();
        verify(values).get("qinghe:catalog:v1:11");
    }

    @Test
    void unavailableRedisDoesNotPreventBrowsing() {
        when(redis.opsForValue()).thenThrow(new RedisConnectionFailureException("测试连接中断"));
        var fallback = service.list(false);
        assertThat(fallback.products()).containsExactly(orange);
        assertThat(fallback.shippingFee()).isEqualTo(600);
        assertThat(fallback.paymentMinutes()).isEqualTo(15);
        verify(db).products();
    }
}
