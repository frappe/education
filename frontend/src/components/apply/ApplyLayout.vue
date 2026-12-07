<template>
  <div class="min-h-screen bg-gray-50">
    <header class="border-b bg-white">
      <div
        class="mx-auto flex h-14 max-w-3xl items-center justify-between px-4"
      >
        <router-link
          :to="{ name: 'Apply' }"
          class="text-lg font-semibold text-gray-900"
        >
          Admissions
        </router-link>
        <div v-if="isLoggedIn" class="flex items-center gap-1">
          <Button
            variant="ghost"
            label="My Applications"
            @click="router.push({ name: 'MyApplications' })"
          />
          <Button
            variant="ghost"
            label="Sign Out"
            :loading="logout.loading"
            @click="logout.submit()"
          />
        </div>
        <a v-else href="/login" class="text-sm text-gray-700 hover:underline">
          Sign In
        </a>
      </div>
    </header>
    <main class="mx-auto max-w-3xl px-4 py-6">
      <slot />
    </main>
  </div>
</template>

<script setup>
import { Button } from 'frappe-ui'
import { useRouter } from 'vue-router'
import { sessionStore } from '@/stores/session'

const router = useRouter()
const { isLoggedIn, logout } = sessionStore()
</script>
