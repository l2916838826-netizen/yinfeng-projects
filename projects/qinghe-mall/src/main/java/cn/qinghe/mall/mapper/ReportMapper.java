package cn.qinghe.mall.mapper;

import java.time.LocalDateTime;
import java.util.List;
import org.apache.ibatis.annotations.Select;
import cn.qinghe.mall.model.Models.*;

public interface ReportMapper {
    @Select("""
        select
          (select count(*) from shop_order where status='PAID') as pending,
          (select count(*) from shop_order where status='PACKING') as packing,
          (select count(*) from shop_order where status='SHIPPED') as shipping,
          (select count(*) from product p join category c on c.id=p.category_id
            where p.stock<=10 and p.on_sale=true and c.enabled=true) as low_stock,
          (select count(*) from product) as products,
          (select count(*) from app_user where user_role='CUSTOMER') as customers
        """)
    Summary summary();

    @Select("""
        select i.product_id, p.name, p.image, sum(i.quantity) as quantity, sum(i.price*i.quantity) as revenue
        from order_item i join shop_order o on i.order_id=o.id join product p on p.id=i.product_id
        where o.status<>'CANCELLED' and o.paid_at>=#{from} and o.paid_at<#{to}
        group by i.product_id,p.name,p.image order by quantity desc,i.product_id limit 10
        """)
    List<Rank> rank(LocalDateTime from, LocalDateTime to);

    @Select("""
        select work_day as date, sum(placed) as orders, sum(paid) as paid,
               sum(total) as revenue, sum(customers) as new_users
        from (
          select cast(created_at as date) work_day,1 placed,0 paid,0 total,0 customers
            from shop_order where created_at>=#{from} and created_at<#{to}
          union all
          select cast(paid_at as date),0,1,total,0 from shop_order
            where status<>'CANCELLED' and paid_at>=#{from} and paid_at<#{to}
          union all
          select cast(created_at as date),0,0,0,1 from app_user
            where user_role='CUSTOMER' and created_at>=#{from} and created_at<#{to}
        ) d group by work_day order by work_day
        """)
    List<Day> days(LocalDateTime from, LocalDateTime to);
}
