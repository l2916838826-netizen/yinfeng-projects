package cn.qinghe.mall.config;

import java.nio.file.Files;
import java.nio.file.Path;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

/** 仅由本机启动脚本启用。停止请求走本地文件，不开放网络关机接口。 */
@Component
@ConditionalOnProperty(name="mall.control-token")
public class LocalControl {
    private final Path signal;
    private final ConfigurableApplicationContext context;

    public LocalControl(@Value("${mall.control-token}") String token, ConfigurableApplicationContext context) {
        if (!token.matches("[a-f0-9]{32}")) throw new IllegalArgumentException("无效的控制标识");
        this.signal=Path.of(".run",token+".stop");
        this.context=context;
    }

    @Scheduled(fixedDelay=1200)
    public void stopWhenRequested() {
        if (Files.isRegularFile(signal) && context.isActive()) {
            Thread shutdown=new Thread(context::close, "mall-shutdown");
            shutdown.setDaemon(false);
            shutdown.start();
        }
    }
}
