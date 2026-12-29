package cn.qinghe.mall.api;

import java.util.Map;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.dao.*;
import org.springframework.http.*;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.validation.BindException;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;
import org.springframework.web.multipart.MaxUploadSizeExceededException;
import org.springframework.web.servlet.resource.NoResourceFoundException;

@RestControllerAdvice
public class ErrorAdvice {
    private static final Logger log = LoggerFactory.getLogger(ErrorAdvice.class);

    @ExceptionHandler(BusinessException.class)
    ResponseEntity<?> domain(BusinessException err) {
        return error(err.status(), err.getMessage());
    }

    @ExceptionHandler(BindException.class)
    ResponseEntity<?> invalid(BindException err) {
        var field = err.getFieldError();
        String msg = field == null ? null : field.getDefaultMessage();
        boolean meaningful = msg != null && (msg.startsWith("请") || msg.startsWith("账号") || msg.startsWith("密码"));
        return error(HttpStatus.BAD_REQUEST, meaningful ? msg : "请检查必填项、长度和数值范围");
    }

    @ExceptionHandler({HttpMessageNotReadableException.class, MethodArgumentTypeMismatchException.class,
        org.springframework.web.bind.MissingServletRequestParameterException.class,
        org.springframework.web.multipart.support.MissingServletRequestPartException.class})
    ResponseEntity<?> params() { return error(HttpStatus.BAD_REQUEST, "请求参数不正确"); }

    @ExceptionHandler(NoResourceFoundException.class)
    ResponseEntity<?> notFound() { return error(HttpStatus.NOT_FOUND, "没有找到该资源"); }

    @ExceptionHandler(MaxUploadSizeExceededException.class)
    ResponseEntity<?> size() { return error(HttpStatus.PAYLOAD_TOO_LARGE, "图片不能超过 4 MB"); }

    @ExceptionHandler(DuplicateKeyException.class)
    ResponseEntity<?> duplicate() { return error(HttpStatus.CONFLICT, "名称或账号已被占用，请更换"); }

    @ExceptionHandler(TransientDataAccessException.class)
    ResponseEntity<?> retry() { return error(HttpStatus.CONFLICT, "当前有其他操作正在提交，请刷新重试"); }

    @ExceptionHandler(org.springframework.web.ErrorResponseException.class)
    ResponseEntity<?> web(org.springframework.web.ErrorResponseException e) {
        return error(e.getStatusCode(), "请求方式或内容不支持");
    }

    @ExceptionHandler(Exception.class)
    ResponseEntity<?> failure(Exception e) {
        log.error("请求处理失败", e);
        return error(HttpStatus.INTERNAL_SERVER_ERROR, "服务暂时不可用，请稍后再试");
    }

    private ResponseEntity<?> error(HttpStatusCode status, String message) {
        return ResponseEntity.status(status).body(Map.of("message", message));
    }
}
