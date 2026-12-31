package cn.qinghe.mall.mapper;

import cn.qinghe.mall.checkout.Submission;
import cn.qinghe.mall.checkout.Submission.Dispatch;
import java.time.LocalDateTime;
import java.util.List;
import org.apache.ibatis.annotations.*;

public interface SubmissionMapper {
    @Insert("""
        insert into order_submission(ticket,user_id,request_id,request_hash,address_hash,payload,
              state,next_send_at,created_at,deadline)
        values(#{ticket},#{userId},#{requestId},#{requestHash},#{addressHash},#{payload},
              'PENDING',#{nextSendAt},#{createdAt},#{deadline})
        """)
    void insert(Submission row);

    @Select("select * from order_submission where user_id=#{uid} and request_id=#{requestId}")
    Submission byRequest(long uid, String requestId);

    @Select("""
        select * from order_submission where user_id=#{uid} and state='PENDING'
        order by created_at desc limit 20
        """)
    List<Submission> pending(long uid);

    @Select("select * from order_submission where ticket=#{ticket}")
    Submission get(String ticket);

    @Select("select * from order_submission where ticket=#{ticket} for update")
    Submission lock(String ticket);

    @Select("""
        select ticket,attempts from order_submission
        where state='PENDING' and next_send_at<=#{now} and deadline>#{now}
        order by next_send_at,ticket limit 48
        """)
    List<Dispatch> due(LocalDateTime now);

    // 只允许一个投递者领取当前轮次。进程崩溃时，租期结束后回到可投递状态。
    @Update("""
        update order_submission set attempts=attempts+1,next_send_at=#{leaseUntil}
        where ticket=#{ticket} and state='PENDING' and attempts=#{attempts}
          and next_send_at<=#{now} and deadline>#{now}
        """)
    int claim(String ticket, int attempts, LocalDateTime now, LocalDateTime leaseUntil);

    @Update("""
        update order_submission set next_send_at=#{retryAt}
        where ticket=#{ticket} and state='PENDING' and attempts=#{attempts}
        """)
    int retry(String ticket, int attempts, LocalDateTime retryAt);

    @Update("""
        update order_submission set state='SUCCEEDED',order_no=#{no},payload=null,finished_at=#{now}
        where ticket=#{ticket} and state='PENDING'
        """)
    int succeed(String ticket, String no, LocalDateTime now);

    @Update("""
        update order_submission set state='FAILED',reason=#{reason},payload=null,finished_at=#{now}
        where ticket=#{ticket} and state='PENDING' and attempts=#{attempts}
        """)
    int fail(String ticket, int attempts, String reason, LocalDateTime now);

    // 普通快照读取候选项，随后按主键逐笔提交。避免两个实例同时范围更新状态索引，
    // 与消费者按主键锁定回执的顺序交叉。状态和过期时间在写入时再次验证。
    @Select("""
        select ticket from order_submission where state='PENDING' and deadline<=#{now}
        order by deadline,ticket limit 100
        """)
    List<String> overdue(LocalDateTime now);

    @Update("""
        update order_submission set state='FAILED',reason='排队已超时，未创建订单，请重新提交',
            payload=null,finished_at=#{now}
        where ticket=#{ticket} and state='PENDING' and deadline<=#{now}
        """)
    int expire(String ticket, LocalDateTime now);
}
