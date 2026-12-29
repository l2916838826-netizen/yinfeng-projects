<script setup lang="ts">
import { Plus, Heart, Minus } from 'lucide-vue-next'
import type { Product } from '../types'
import { addToCart, viewing, liked, favorite, inCart, quantity, catalog } from '../store'
import { money, brief } from '../http'
defineProps<{ product: Product; eager?: boolean }>()
</script>
<template>
  <article class="product-card" :class="{ soldout: !product.stock }">
    <div class="product-top">
      <button class="product-image" :aria-label="'查看' + product.name" @click="viewing = product.id">
        <img
          :src="product.image"
          :alt="product.name"
          width="410"
          height="410"
          :loading="eager ? 'eager' : 'lazy'"
        />
      </button>
      <span v-if="product.badge" class="product-label">{{ product.badge }}</span>
      <button
        class="heart icon"
        :aria-label="(liked(product.id) ? '取消收藏' : '收藏') + product.name"
        :aria-pressed="liked(product.id)"
        @click="favorite(product.id)"
      >
        <Heart :size="18" :fill="liked(product.id) ? 'currentColor' : 'none'" />
      </button>
    </div>
    <div class="product-info">
      <h3>
        <button @click="viewing = product.id">{{ product.name }}</button>
      </h3>
      <p>{{ product.unit }}</p>
      <div class="product-buy">
        <div class="prices">
          <strong><small>¥</small>{{ money(product.price) }}</strong>
          <del v-if="product.price < product.listPrice && !inCart(product.id)"
            >¥{{ brief(product.listPrice) }}</del
          >
        </div>
        <span class="stock-out" v-if="!product.stock">已售罄</span>
        <div class="mini-qty" v-else>
          <template v-if="inCart(product.id)">
            <button class="minus" :aria-label="'减少' + product.name" @click="quantity(product.id, -1, true)">
              <Minus :size="15" />
            </button>
            <b>{{ inCart(product.id) }}</b>
          </template>
          <button
            class="add"
            :aria-label="'加购' + product.name"
            :disabled="!catalog.open || inCart(product.id) >= Math.min(product.stock, 99)"
            @click="addToCart(product)"
          >
            <Plus :size="20" :stroke-width="2.5" />
          </button>
        </div>
      </div>
    </div>
  </article>
</template>
