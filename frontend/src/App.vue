<template>
  <ApplyLayout v-if="route.meta.layout === 'apply'">
    <router-view />
  </ApplyLayout>
  <div v-else>
    <div class="flex h-screen w-screen">
      <div class="h-full border-r bg-gray-50">
        <Sidebar />
      </div>
      <div class="flex-1 flex flex-col h-full overflow-auto">
        <Navbar />
        <router-view class="flex-1 overflow-auto" />
      </div>
    </div>
  </div>
  <ToastProvider />
</template>

<script setup>
import Sidebar from '@/components/Sidebar.vue'
import Navbar from '@/components/Navbar.vue'
import ApplyLayout from '@/components/apply/ApplyLayout.vue'
import { RouterView, useRoute } from 'vue-router'
import { ToastProvider } from 'frappe-ui'

const route = useRoute()
</script>
