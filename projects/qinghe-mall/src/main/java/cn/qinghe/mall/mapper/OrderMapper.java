package cn.qinghe.mall.mapper;

import java.time.LocalDateTime;
import java.util.List;
import org.apache.ibatis.annotations.*;
import cn.qinghe.mall.model.Models.*;

public interface OrderMapper {
    @Select("select * from shop_order where user_id=#{uid} and request_id=#{requestId}")
    Order previous(long uid, String requestId);

    @Select("select * from shop_order where order_no=#{no}")
    Order find(String no);

    @Select("select * from shop_order where order_no=#{no} for update")
    Order lock(String no);

    @Select("select order_no from shop_order where status='UNPAID' and expires_at<=#{now} order by expires_at limit 100")
    List<String> expired(LocalDateTime now);

    @Insert("""
        insert into shop_order(order_no,user_id,request_id,status,recipient,phone,address,remark,
                               subtotal,shipping,total,created_at,expires_at)
        values(#{o.orderNo},#{o.userId},#{o.requestId},'UNPAID',#{o.recipient},#{o.phone},#{o.address},
               #{o.remark},#{o.subtotal},#{o.shipping},#{o.total},#{o.createdAt},#{o.expiresAt})
        """)
    @Options(useGeneratedKeys=true,keyProperty="key.id")
    void create(Key key, Order o);

    @Insert("""
        insert into order_item(order_id,product_id,name,image,unit,price,quantity)
        values(#{orderId},#{productId},#{name},#{image},#{unit},#{price},#{quantity})
        """)
    void add(Item i);

    @Insert("""
        insert into order_event(order_id,status,message,created_at) values(#{id},#{status},#{message},#{now})
        """)
    void event(long id, Status status, String message, LocalDateTime now);

    @Update("""
        update shop_order set status=#{next},
          paid_at=case when #{next}='PAID' then #{now} else paid_at end,
          shipped_at=case when #{next}='SHIPPED' then #{now} else shipped_at end,
          finished_at=case when #{next}='COMPLETED' then #{now} else finished_at end,
          cancelled_at=case when #{next}='CANCELLED' then #{now} else cancelled_at end,
          cancel_reason=#{reason}
          where id=#{id} and status=#{current}
        """)
    int transition(long id, Status current, Status next, LocalDateTime now, String reason);

    @Update("update shop_order set reminded_at=#{now} where id=#{id}")
    void remind(long id, LocalDateTime now);

    String CONDITIONS = """
        from shop_order o
        <where>
          <if test="uid!=null"> o.user_id=#{uid} </if>
          <if test="status!=null"> and o.status=#{status} </if>
          <if test="q!=null and q!=''">
            and (locate(#{q},o.order_no)>0 or locate(#{q},o.recipient)>0 or locate(#{q},o.phone)>0
                 or exists(select 1 from order_item i where i.order_id=o.id and locate(#{q},i.name)>0))
          </if>
        </where>
        """;

    @Select("<script>select count(*) " + CONDITIONS + "</script>")
    long count(Long uid, Status status, String q);

    @Select("<script>select o.* " + CONDITIONS + "order by o.id desc limit #{size} offset #{offset}</script>")
    List<Order> page(Long uid, Status status, String q, int size, int offset);

    String IN_IDS = "<foreach collection='ids' item='oid' open='(' separator=',' close=')'>#{oid}</foreach>";

    @Select("<script>select * from order_item where order_id in " + IN_IDS + " order by product_id</script>")
    List<Item> items(@Param("ids") List<Long> ids);

    @Select("<script>select * from order_event where order_id in " + IN_IDS + " order by id</script>")
    List<Event> events(@Param("ids") List<Long> ids);
}
