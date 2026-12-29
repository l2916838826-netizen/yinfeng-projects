package cn.qinghe.mall.api;

import org.springframework.http.HttpStatus;

public class BusinessException extends RuntimeException {
    private final HttpStatus status;

    public BusinessException(HttpStatus status, String message) {
        super(message);
        this.status = status;
    }

    public HttpStatus status() { return status; }

    public static BusinessException bad(String reason) {
        return new BusinessException(HttpStatus.BAD_REQUEST, reason);
    }

    public static BusinessException conflict(String reason) {
        return new BusinessException(HttpStatus.CONFLICT, reason);
    }

    public static BusinessException missing(String reason) {
        return new BusinessException(HttpStatus.NOT_FOUND, reason);
    }

    public static BusinessException unauthorized() {
        return new BusinessException(HttpStatus.UNAUTHORIZED, "请重新登录");
    }
}
