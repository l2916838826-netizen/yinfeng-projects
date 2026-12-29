package cn.qinghe.mall.mapper;

import java.util.List;
import org.apache.ibatis.annotations.*;
import cn.qinghe.mall.model.Models.*;
import cn.qinghe.mall.model.Requests.*;

public interface CatalogMapper {
    @Select("select open_for_orders,catalog_version from shop_config where id=1")
    Shop shop();

    @Insert("insert into shop_config(id,open_for_orders,catalog_version) values(1,true,1)")
    void init();

    @Update("update shop_config set catalog_version=catalog_version+1 where id=1")
    void bumpVersion();

    @Update("update shop_config set open_for_orders=#{open},catalog_version=catalog_version+1 where id=1")
    void business(boolean open);

    @Select("select * from category order by sort_no,id")
    List<Category> categories();

    @Select("select * from category where id=#{id}")
    Category category(long id);

    @Insert("insert into category(name,icon,sort_no,enabled) values(#{c.name},#{c.icon},#{c.sortNo},#{c.enabled})")
    @Options(useGeneratedKeys=true,keyProperty="key.id")
    void createCategory(Key key, CategoryForm c);

    @Update("""
        update category set name=#{c.name},icon=#{c.icon},sort_no=#{c.sortNo},enabled=#{c.enabled}
        where id=#{id}
        """)
    int editCategory(long id, CategoryForm c);

    @Delete("delete from category where id=#{id} and not exists(select 1 from product where category_id=#{id})")
    int removeCategory(long id);

    String PRODUCT = """
        select p.*,c.name as category_name,(c.enabled and p.on_sale) as available,
          coalesce((select sum(i.quantity) from order_item i join shop_order o on i.order_id=o.id
            where i.product_id=p.id and o.paid_at is not null and o.status <> 'CANCELLED'),0) as sold
        from product p join category c on p.category_id=c.id
        """;

    @Select(PRODUCT + " order by p.featured desc, p.id")
    List<Product> products();

    @Select(PRODUCT + " where p.id=#{id}")
    Product product(long id);

    @Select("select id from product where id=#{id} for update")
    Long lock(long id);

    @Insert("""
        insert into product(category_id,name,description,unit,origin,image,price,list_price,stock,badge,featured,on_sale)
        values(#{p.categoryId},#{p.name},#{p.description},#{p.unit},#{p.origin},#{p.image},#{p.price},
               #{p.listPrice},#{p.stock},#{p.badge},#{p.featured},#{p.onSale})
        """)
    @Options(useGeneratedKeys=true,keyProperty="key.id")
    void insert(Key key, ProductForm p);

    @Update("""
        update product set category_id=#{p.categoryId},name=#{p.name},description=#{p.description},unit=#{p.unit},
          origin=#{p.origin},image=#{p.image},price=#{p.price},list_price=#{p.listPrice},stock=#{p.stock},
          badge=#{p.badge},featured=#{p.featured},on_sale=#{p.onSale},version=version+1
        where id=#{id} and version=#{p.version}
        """)
    int edit(long id, ProductForm p);

    @Update("update product set on_sale=#{enabled},version=version+1 where id=#{id}")
    int toggle(long id, boolean enabled);

    // 预占时同时检查价格、上架状态、分类与库存，避免读写间隙发生超卖。
    @Update("""
        update product set stock=stock-#{qty},version=version+1
        where id=#{pid} and stock>=#{qty} and on_sale=true and price=#{price} and version=#{version}
          and category_id in (select id from category where enabled=true)
        """)
    int reserve(long pid, int qty, int price, long version);

    @Update("update product set stock=stock+#{qty},version=version+1 where id=#{pid}")
    void release(long pid, int qty);
}
