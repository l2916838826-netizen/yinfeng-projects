/**
 * 在可丢弃的演示库执行。每次新增 12 个虚构顾客、一个测试商品以及取消后的测试订单。
 * 两个本机进程都必须启用 MQ，且共享数据库、Redis 和同一 RabbitMQ 队列。
 */
import assert from "node:assert/strict";
import { randomUUID } from "node:crypto";
import { setTimeout as wait } from "node:timers/promises";

const ports = (process.env.QH_MQ_TEST_PORTS || "18094,18095")
  .split(",")
  .map(Number);
assert.ok(
  ports.length === 2 &&
    new Set(ports).size === 2 &&
    ports.every((p) => Number.isInteger(p) && p > 0 && p < 65536),
);
const run = randomUUID().replaceAll("-", "").slice(0, 10);
const quantity = 3;
const buyers = 12;

async function connect(port) {
  let cookie = "";
  let csrf = "";
  async function request(
    path,
    body,
    method = body ? "POST" : "GET",
    expected = 200,
  ) {
    const response = await fetch("http://127.0.0.1:" + port + "/api" + path, {
      method,
      redirect: "error",
      signal: AbortSignal.timeout(15000),
      headers: {
        cookie,
        "X-CSRF-Token": csrf,
        "Content-Type": "application/json",
      },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    const updated = response.headers.get("set-cookie");
    if (updated) cookie = updated.split(";")[0];
    const text = await response.text();
    assert.equal(
      response.status,
      expected,
      method +
        " " +
        path +
        " 返回 " +
        response.status +
        " " +
        text.slice(0, 120),
    );
    return text ? JSON.parse(text) : undefined;
  }
  const session = await request("/auth/session");
  assert.equal(session.demo, true, "仅可在本机演示测试库运行");
  assert.equal(session.asyncOrders, true, "两个实例都须开启异步下单");
  csrf = session.csrf;
  return request;
}

async function poll(client, requestId) {
  const stop = Date.now() + 60000;
  while (Date.now() < stop) {
    const result = await client("/me/order-requests/" + requestId);
    if (result.state !== "PENDING") return result;
    await wait(240);
  }
  throw new Error("等待下单结果超时，请检查消费者日志和 Redis 连通性");
}

const admin = await connect(ports[0]);
await admin("/auth/login?admin=true", {
  username: "admin",
  password: "Qinghe@2026",
});
const peer = await connect(ports[1]);
const catalog = await admin("/admin/catalog");
assert.ok(catalog.open && catalog.categories.some((c) => c.enabled));
const product = await admin("/admin/products", {
  categoryId: catalog.categories.find((c) => c.enabled).id,
  name: "并发验收橙 " + run,
  description: "仅用于本地 MQ 抢购测试",
  unit: "1 箱",
  origin: "测试产地",
  image: "/images/p7.webp",
  price: 2990,
  listPrice: 2990,
  stock: quantity,
  badge: "测试",
  featured: false,
  onSale: true,
  version: 0,
});
const info = "/public/products/" + product.id;
try {
  assert.equal(
    (await peer(info)).name,
    product.name,
    "两个实例应共用一个数据库",
  );
  const people = await Promise.all(
    Array.from({ length: buyers }, async (_, i) => {
      const port = ports[i % ports.length];
      const client = await connect(port);
      const user = {
        username: "mq_" + run + "_" + i,
        nickname: "测试顾客" + i,
        password: randomUUID(),
      };
      await client("/auth/register", user);
      const address = await client("/me/addresses", {
        recipient: "测试顾客",
        phone: "13800000006",
        area: "上海市",
        detail: "测试路 1 号",
        isDefault: true,
      });
      const form = {
        requestId: randomUUID(),
        addressId: address.id,
        items: [{ productId: product.id, quantity: 1 }],
        remark: "验收 " + run,
        expectedTotal:
          2990 + (2990 < catalog.freeShipping ? catalog.shippingFee : 0),
        fromCart: false,
      };
      // 第二次提交来自另一个独立进程中的同一顾客，验证幂等不依赖单机 Session。
      const duplicate = await connect(ports[(i + 1) % ports.length]);
      await duplicate("/auth/login", user);
      return { client, duplicate, form };
    }),
  );
  console.log(
    "在两个实例同时提交 " +
      buyers * 2 +
      " 个请求，用户 " +
      buyers +
      " 位，可售库存 " +
      quantity,
  );
  const receipts = await Promise.all(
    people.map(async ({ client, duplicate, form }) => {
      const results = await Promise.all(
        [client, duplicate].map((call) =>
          call("/me/orders", form, "POST", 202),
        ),
      );
      assert.ok(results.every((x) => x.requestId === form.requestId));
      const result = await poll(duplicate, form.requestId);
      const check = await client("/me/order-requests/" + form.requestId);
      assert.deepEqual(result, check);
      const page = await client("/me/orders");
      assert.equal(page.total, result.state === "SUCCEEDED" ? 1 : 0);
      return { client, duplicate, result };
    }),
  );
  const wins = receipts.filter((r) => r.result.state === "SUCCEEDED");
  const losses = receipts.filter((r) => r.result.state === "FAILED");
  assert.equal(wins.length, quantity);
  assert.equal(new Set(wins.map((x) => x.result.orderNo)).size, quantity);
  assert.equal(losses.length, buyers - quantity);
  assert.ok(losses.every((r) => r.result.reason.includes("库存")));
  assert.equal((await admin(info)).stock, 0);
  assert.equal((await peer(info)).stock, 0);
  const orders = await admin(
    "/admin/orders?q=" + encodeURIComponent(product.name),
  );
  assert.equal(orders.total, quantity);
  console.log(
    "成功 " +
      wins.length +
      " 单，库存不足 " +
      losses.length +
      " 单，剩余库存 0，无重复订单",
  );
  await Promise.all(
    wins.map(async ({ client, duplicate, result }) => {
      const url = "/me/orders/" + result.orderNo + "/cancel";
      const cancelled = await Promise.all(
        [client, duplicate].map((call) => call(url, { reason: "验收完成" })),
      );
      assert.ok(cancelled.every((x) => x.order.status === "CANCELLED"));
    }),
  );
  assert.equal((await admin(info)).stock, quantity);
  console.log("PASS  两个实例重复取消后库存恢复至 " + quantity + " 件");
} finally {
  await admin(
    "/admin/products/" + product.id + "/sale",
    { enabled: false },
    "PUT",
  );
}
