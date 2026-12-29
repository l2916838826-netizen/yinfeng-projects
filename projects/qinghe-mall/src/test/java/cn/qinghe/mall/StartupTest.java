package cn.qinghe.mall;

import cn.qinghe.mall.mapper.*;
import java.time.LocalDate;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;
import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(properties="spring.datasource.url=jdbc:h2:mem:qinghe;MODE=MySQL;DATABASE_TO_LOWER=TRUE;DB_CLOSE_DELAY=-1;LOCK_TIMEOUT=15000")
@ActiveProfiles("test")
class StartupTest {
    @Autowired CatalogMapper products;
    @Autowired MemberMapper members;
    @Autowired ReportMapper reports;

    @Test
    void schemaAndSeed() {
        assertThat(products.categories()).hasSizeGreaterThanOrEqualTo(9);
        assertThat(products.products()).hasSizeGreaterThanOrEqualTo(36);
        assertThat(products.product(7).name()).isEqualTo("赣南脐橙");
        assertThat(members.addresses(members.byName("demo").id()).get(0).isDefault()).isTrue();
        assertThat(reports.summary().products()).isGreaterThanOrEqualTo(36);
        var today = LocalDate.now().atStartOfDay();
        assertThat(reports.days(today.minusDays(1),today.plusDays(2))).isNotEmpty();
    }
}
