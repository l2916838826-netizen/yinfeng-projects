-- 可在 H2 MySQL 模式或 MySQL 8 的空库中多次执行。金额全部使用分。
CREATE TABLE IF NOT EXISTS app_user (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(32) NOT NULL UNIQUE,
    nickname VARCHAR(32) NOT NULL,
    password_hash VARCHAR(100) NOT NULL,
    user_role VARCHAR(12) NOT NULL,
    enabled BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS shop_config (
    id INT PRIMARY KEY,
    open_for_orders BOOLEAN NOT NULL,
    catalog_version BIGINT NOT NULL
);

CREATE TABLE IF NOT EXISTS category (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(20) NOT NULL UNIQUE,
    icon VARCHAR(180) NOT NULL,
    sort_no INT NOT NULL,
    enabled BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS product (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    category_id BIGINT NOT NULL,
    name VARCHAR(64) NOT NULL,
    description VARCHAR(500) NOT NULL,
    unit VARCHAR(32) NOT NULL,
    origin VARCHAR(40) NOT NULL,
    image VARCHAR(180) NOT NULL,
    price INT NOT NULL,
    list_price INT NOT NULL,
    stock INT NOT NULL,
    badge VARCHAR(10) NOT NULL DEFAULT '',
    featured BOOLEAN NOT NULL DEFAULT FALSE,
    on_sale BOOLEAN NOT NULL DEFAULT TRUE,
    version BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_product_category FOREIGN KEY (category_id) REFERENCES category(id),
    CONSTRAINT valid_price CHECK (price>0 AND list_price>=price),
    CONSTRAINT valid_stock CHECK (stock>=0)
);

CREATE TABLE IF NOT EXISTS favorite (
    user_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY(user_id, product_id),
    FOREIGN KEY (user_id) REFERENCES app_user(id),
    FOREIGN KEY (product_id) REFERENCES product(id)
);

CREATE TABLE IF NOT EXISTS cart_item (
    user_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INT NOT NULL,
    PRIMARY KEY (user_id, product_id),
    FOREIGN KEY (user_id) REFERENCES app_user(id),
    FOREIGN KEY (product_id) REFERENCES product(id),
    CONSTRAINT valid_quantity CHECK(quantity BETWEEN 1 AND 99)
);

CREATE TABLE IF NOT EXISTS address_book (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT NOT NULL,
    recipient VARCHAR(32) NOT NULL,
    phone VARCHAR(16) NOT NULL,
    area VARCHAR(80) NOT NULL,
    detail VARCHAR(120) NOT NULL,
    is_default BOOLEAN NOT NULL,
    FOREIGN KEY (user_id) REFERENCES app_user(id)
);

CREATE TABLE IF NOT EXISTS shop_order (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    order_no VARCHAR(32) NOT NULL UNIQUE,
    user_id BIGINT NOT NULL,
    request_id VARCHAR(64) NOT NULL,
    status VARCHAR(18) NOT NULL,
    recipient VARCHAR(32) NOT NULL,
    phone VARCHAR(16) NOT NULL,
    address VARCHAR(220) NOT NULL,
    remark VARCHAR(160) NOT NULL,
    subtotal BIGINT NOT NULL,
    shipping INT NOT NULL,
    total BIGINT NOT NULL,
    created_at TIMESTAMP NOT NULL,
    expires_at TIMESTAMP NOT NULL,
    paid_at TIMESTAMP NULL,
    shipped_at TIMESTAMP NULL,
    finished_at TIMESTAMP NULL,
    cancelled_at TIMESTAMP NULL,
    reminded_at TIMESTAMP NULL,
    cancel_reason VARCHAR(160),
    CONSTRAINT one_submit UNIQUE(user_id, request_id),
    FOREIGN KEY (user_id) REFERENCES app_user(id),
    INDEX ix_order_pending(status, expires_at),
    INDEX ix_order_paid(paid_at),
    INDEX ix_order_user(user_id, created_at)
);

CREATE TABLE IF NOT EXISTS order_item (
    order_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    name VARCHAR(64) NOT NULL,
    image VARCHAR(180) NOT NULL,
    unit VARCHAR(32) NOT NULL,
    price INT NOT NULL,
    quantity INT NOT NULL,
    PRIMARY KEY(order_id, product_id),
    FOREIGN KEY (order_id) REFERENCES shop_order(id),
    FOREIGN KEY (product_id) REFERENCES product(id)
);

CREATE TABLE IF NOT EXISTS order_event (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    status VARCHAR(18) NOT NULL,
    message VARCHAR(200) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (order_id) REFERENCES shop_order(id)
);

-- 一条记录兼作持久化发件箱和顾客可查询的下单回执。终态清除包含备注的请求正文。
CREATE TABLE IF NOT EXISTS order_submission (
    ticket VARCHAR(32) PRIMARY KEY,
    user_id BIGINT NOT NULL,
    request_id VARCHAR(64) NOT NULL,
    request_hash CHAR(64) NOT NULL,
    address_hash CHAR(64) NOT NULL,
    payload TEXT,
    state VARCHAR(16) NOT NULL,
    order_no VARCHAR(32),
    reason VARCHAR(200),
    attempts INT NOT NULL DEFAULT 0,
    next_send_at TIMESTAMP(3) NOT NULL,
    created_at TIMESTAMP(3) NOT NULL,
    deadline TIMESTAMP(3) NOT NULL,
    finished_at TIMESTAMP(3) NULL,
    CONSTRAINT submission_once UNIQUE (user_id, request_id),
    CONSTRAINT submission_state CHECK (state IN ('PENDING','SUCCEEDED','FAILED')),
    FOREIGN KEY (user_id) REFERENCES app_user(id),
    INDEX ix_submission_send (state, next_send_at),
    INDEX ix_submission_deadline (state, deadline),
    INDEX ix_submission_user (user_id, created_at)
);
