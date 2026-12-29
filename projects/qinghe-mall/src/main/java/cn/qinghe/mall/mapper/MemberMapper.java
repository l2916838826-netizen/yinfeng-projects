package cn.qinghe.mall.mapper;

import java.util.List;
import org.apache.ibatis.annotations.*;
import cn.qinghe.mall.model.Models.*;
import cn.qinghe.mall.model.Requests.AddressForm;

public interface MemberMapper {
    @Select("select * from app_user where username=#{name}")
    User byName(String name);

    @Select("select * from app_user where id=#{id}")
    User byId(long id);

    @Select("select id from app_user where id=#{id} for update")
    Long lock(long id);

    @Select("select * from app_user where user_role <> 'ADMIN' order by id desc")
    List<User> members();

    @Insert("""
        insert into app_user(username,nickname,password_hash,user_role)
        values(#{username},#{nickname},#{hash},#{role})
        """)
    @Options(useGeneratedKeys=true,keyProperty="key.id")
    void insert(Key key, String username, String nickname, String hash, String role);

    @Update("update app_user set enabled=#{enabled} where id=#{id} and user_role <> 'ADMIN'")
    int toggle(long id, boolean enabled);

    @Update("update app_user set password_hash=#{hash} where id=#{id}")
    void password(long id, String hash);

    @Select("select * from address_book where user_id=#{uid} order by is_default desc,id desc")
    List<Address> addresses(long uid);

    @Select("select * from address_book where user_id=#{uid} and id=#{id}")
    Address address(long uid, long id);

    @Update("update address_book set is_default=false where user_id=#{uid}")
    void clearDefault(long uid);

    @Update("update address_book set is_default=true where user_id=#{uid} and id=#{id}")
    int selectDefault(long uid, long id);

    @Insert("""
        insert into address_book(user_id,recipient,phone,area,detail,is_default)
        values(#{uid},#{a.recipient},#{a.phone},#{a.area},#{a.detail},#{isDefault})
        """)
    @Options(useGeneratedKeys=true,keyProperty="key.id")
    void insertAddress(Key key, long uid, AddressForm a, boolean isDefault);

    @Update("""
        update address_book set recipient=#{a.recipient},phone=#{a.phone},area=#{a.area},
          detail=#{a.detail},is_default=#{isDefault} where user_id=#{uid} and id=#{id}
        """)
    int updateAddress(long id, long uid, AddressForm a, boolean isDefault);

    @Delete("delete from address_book where user_id=#{uid} and id=#{id}")
    int deleteAddress(long uid, long id);

    @Select("select product_id from favorite where user_id=#{uid} order by created_at desc,product_id desc")
    List<Long> favorites(long uid);

    @Insert("insert into favorite(user_id,product_id) values(#{uid},#{pid})")
    void favorite(long uid, long pid);

    @Delete("delete from favorite where user_id=#{uid} and product_id=#{pid}")
    void unfavorite(long uid, long pid);

    @Select("select product_id,quantity from cart_item where user_id=#{uid} order by product_id")
    List<CartLine> cart(long uid);

    @Select("select quantity from cart_item where user_id=#{uid} and product_id=#{pid}")
    Integer quantity(long uid, long pid);

    @Insert("insert into cart_item(user_id,product_id,quantity) values(#{uid},#{pid},#{qty})")
    void add(long uid, long pid, int qty);

    @Update("update cart_item set quantity=#{qty} where user_id=#{uid} and product_id=#{pid}")
    void change(long uid, long pid, int qty);

    @Delete("delete from cart_item where user_id=#{uid} and product_id=#{pid}")
    void remove(long uid, long pid);
}
