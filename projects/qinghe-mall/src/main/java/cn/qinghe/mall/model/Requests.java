package cn.qinghe.mall.model;

import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import java.util.List;

public final class Requests {
    private Requests() {}

    public record Login(@NotBlank @Size(max=32) String username, @NotBlank @Size(max=64) String password) {}
    public record Register(
        @NotNull @Pattern(regexp="[a-zA-Z0-9_]{4,24}", message="账号请用 4 至 24 位字母、数字或下划线") String username,
        @NotBlank @Size(min=8,max=48,message="密码长度应为 8 至 48 位") String password,
        @NotBlank @Size(max=24) String nickname) {}
    public record Password(@NotBlank @Size(max=64) String currentPassword,
                           @NotBlank @Size(min=8,max=48) String newPassword) {}
    public record AddressForm(
        @NotBlank @Size(max=32) String recipient,
        @NotNull @Pattern(regexp="1[3-9][0-9]{9}",message="请填写 11 位手机号") String phone,
        @NotBlank @Size(max=80) String area, @NotBlank @Size(max=120) String detail, boolean isDefault) {}
    public record Line(@Positive long productId, @Min(1) @Max(99) int quantity) {}
    public record Merge(@NotNull @Size(max=100) List<@NotNull @Valid Line> cart,
                        @NotNull @Size(max=200) List<@NotNull @Positive Long> favorites) {}
    public record Quantity(@NotNull @Min(0) @Max(99) Integer quantity) {}
    public record Checkout(
        @NotBlank @Pattern(regexp="[a-zA-Z0-9_-]{12,64}") String requestId,
        @Positive long addressId,
        @NotEmpty @Size(max=100) List<@NotNull @Valid Line> items,
        @NotNull @Size(max=160) String remark,
        @Positive long expectedTotal,
        boolean fromCart) {}
    public record Reason(@NotBlank @Size(max=120) String reason) {}
    public record Switch(@NotNull Boolean enabled) {}
    public record CategoryForm(@NotBlank @Size(max=20) String name, @NotBlank @Size(max=180) String icon,
                               @Min(0) @Max(9999) int sortNo, boolean enabled) {}
    public record ProductForm(@Positive long categoryId, @NotBlank @Size(max=64) String name,
        @NotBlank @Size(max=500) String description, @NotBlank @Size(max=32) String unit,
        @NotBlank @Size(max=40) String origin, @NotBlank @Size(max=180) String image,
        @Min(1) @Max(9999999) int price, @Min(1) @Max(9999999) int listPrice,
        @Min(0) @Max(999999) int stock, @NotNull @Size(max=10) String badge, boolean featured,
        boolean onSale, @PositiveOrZero long version) {}
}
